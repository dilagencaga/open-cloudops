import asyncio
from typing import Any

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException

from app.config import Settings
from app.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UpstreamUnavailableError,
    ValidationError,
)
from app.schemas import DeploymentSummary
from app.security import mask_sensitive_text

MANAGED_BY_LABEL = "app.kubernetes.io/managed-by"
MANAGED_BY_VALUE = "open-cloudops"
REVISION_ANNOTATION = "deployment.kubernetes.io/revision"


class KubernetesAdapter:
    """Scoped Kubernetes workload adapter restricted to a single namespace."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._namespace = settings.kube_namespace
        self._apps_v1: client.AppsV1Api | None = None
        self._core_v1: client.CoreV1Api | None = None

    def _ensure_clients(self) -> tuple[client.AppsV1Api, client.CoreV1Api]:
        if self._apps_v1 is not None and self._core_v1 is not None:
            return self._apps_v1, self._core_v1
        try:
            api_client = None
            if self._settings.kubeconfig_path:
                api_client = config.new_client_from_config(
                    config_file=self._settings.kubeconfig_path
                )
            else:
                try:
                    config.load_incluster_config()
                except config.ConfigException:
                    api_client = config.new_client_from_config()
            self._apps_v1 = client.AppsV1Api(api_client=api_client)
            self._core_v1 = client.CoreV1Api(api_client=api_client)
            return self._apps_v1, self._core_v1
        except Exception as exc:
            raise UpstreamUnavailableError(
                "Kubernetes client configuration is unavailable"
            ) from exc

    async def _run(self, fn: Any, *args: Any, **kwargs: Any) -> Any:
        try:
            return await asyncio.wait_for(
                asyncio.to_thread(fn, *args, **kwargs),
                timeout=self._settings.k8s_timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            raise UpstreamUnavailableError(
                "Kubernetes API request timed out"
            ) from exc
        except ApiException as exc:
            if exc.status == 404:
                raise NotFoundError("Deployment not found") from exc
            if exc.status == 409:
                raise ConflictError("Kubernetes resource conflict") from exc
            if exc.status == 403:
                raise ForbiddenError("Kubernetes RBAC denied the operation") from exc
            if exc.status in (400, 422):
                raise ValidationError("Kubernetes rejected the manifest parameters") from exc
            raise UpstreamUnavailableError(
                f"Kubernetes API error (status {exc.status})"
            ) from exc
        except UpstreamUnavailableError:
            raise
        except Exception as exc:
            raise UpstreamUnavailableError("Kubernetes API is unreachable") from exc

    @staticmethod
    def _derive_status(dep: client.V1Deployment) -> str:
        desired = dep.spec.replicas if dep.spec and dep.spec.replicas is not None else 0
        ready = (dep.status.ready_replicas or 0) if dep.status else 0
        available = (dep.status.available_replicas or 0) if dep.status else 0
        if desired == 0:
            return "ScaledToZero"
        if ready == desired and available == desired:
            return "Healthy"
        return "Progressing"

    @classmethod
    def _map_deployment(cls, dep: client.V1Deployment) -> DeploymentSummary:
        meta = dep.metadata
        labels = (meta.labels or {}) if meta else {}
        annotations = (meta.annotations or {}) if meta else {}
        containers = (
            dep.spec.template.spec.containers
            if dep.spec and dep.spec.template and dep.spec.template.spec
            else []
        )
        image = containers[0].image if containers else "unknown"
        rev_str = annotations.get(REVISION_ANNOTATION)
        revision = int(rev_str) if rev_str and rev_str.isdigit() else None
        desired = dep.spec.replicas if dep.spec and dep.spec.replicas is not None else 0
        ready = (dep.status.ready_replicas or 0) if dep.status else 0
        available = (dep.status.available_replicas or 0) if dep.status else 0
        created_at = (
            meta.creation_timestamp.isoformat()
            if meta and meta.creation_timestamp
            else None
        )
        return DeploymentSummary(
            name=meta.name if meta and meta.name else "unknown",
            namespace=meta.namespace if meta and meta.namespace else "",
            image=image or "unknown",
            desired_replicas=desired,
            ready_replicas=ready,
            available_replicas=available,
            status=cls._derive_status(dep),
            managed_by_platform=labels.get(MANAGED_BY_LABEL) == MANAGED_BY_VALUE,
            revision=revision,
            created_at=created_at,
        )

    async def check_ready(self) -> bool:
        try:
            apps_v1, _ = self._ensure_clients()
            await self._run(
                apps_v1.list_namespaced_deployment,
                namespace=self._namespace,
                limit=1,
            )
            return True
        except Exception:
            return False

    async def list_deployments(self) -> list[DeploymentSummary]:
        apps_v1, _ = self._ensure_clients()
        result = await self._run(
            apps_v1.list_namespaced_deployment,
            namespace=self._namespace,
        )
        return [self._map_deployment(item) for item in result.items]

    async def create_deployment(
        self, name: str, image: str, replicas: int
    ) -> DeploymentSummary:
        if image not in self._settings.cloudops_allowed_images:
            raise ValidationError(
                f"Image '{image}' is not in the allowed image list"
            )
        if replicas < 1 or replicas > self._settings.cloudops_max_replicas:
            raise ValidationError(
                f"Replicas must be between 1 and {self._settings.cloudops_max_replicas}"
            )

        apps_v1, core_v1 = self._ensure_clients()
        container_port = 5678 if "http-echo" in image else 80
        labels = {
            "app.kubernetes.io/name": name,
            MANAGED_BY_LABEL: MANAGED_BY_VALUE,
            "app.kubernetes.io/part-of": "open-cloudops",
        }
        deployment = client.V1Deployment(
            metadata=client.V1ObjectMeta(name=name, namespace=self._namespace, labels=labels),
            spec=client.V1DeploymentSpec(
                replicas=replicas,
                revision_history_limit=5,
                selector=client.V1LabelSelector(match_labels={"app.kubernetes.io/name": name}),
                template=client.V1PodTemplateSpec(
                    metadata=client.V1ObjectMeta(labels=labels),
                    spec=client.V1PodSpec(
                        automount_service_account_token=False,
                        containers=[
                            client.V1Container(
                                name=name,
                                image=image,
                                image_pull_policy="IfNotPresent",
                                ports=[
                                    client.V1ContainerPort(
                                        name="http", container_port=container_port
                                    )
                                ],
                                resources=client.V1ResourceRequirements(
                                    requests={"cpu": "50m", "memory": "64Mi"},
                                    limits={"cpu": "200m", "memory": "128Mi"},
                                ),
                                readiness_probe=client.V1Probe(
                                    tcp_socket=client.V1TCPSocketAction(port=container_port),
                                    initial_delay_seconds=2,
                                    period_seconds=5,
                                    timeout_seconds=2,
                                ),
                                liveness_probe=client.V1Probe(
                                    tcp_socket=client.V1TCPSocketAction(port=container_port),
                                    initial_delay_seconds=10,
                                    period_seconds=10,
                                    timeout_seconds=2,
                                ),
                            )
                        ],
                    ),
                ),
            ),
        )
        created = await self._run(
            apps_v1.create_namespaced_deployment,
            namespace=self._namespace,
            body=deployment,
        )

        service = client.V1Service(
            metadata=client.V1ObjectMeta(name=name, namespace=self._namespace, labels=labels),
            spec=client.V1ServiceSpec(
                type="ClusterIP",
                selector={"app.kubernetes.io/name": name},
                ports=[
                    client.V1ServicePort(
                        name="http", port=80, target_port=container_port
                    )
                ],
            ),
        )
        try:
            await self._run(
                core_v1.create_namespaced_service,
                namespace=self._namespace,
                body=service,
            )
        except ConflictError:
            pass

        return self._map_deployment(created)

    async def scale_deployment(self, name: str, replicas: int) -> DeploymentSummary:
        if replicas < 0 or replicas > self._settings.cloudops_max_replicas:
            raise ValidationError(
                f"Replicas must be between 0 and {self._settings.cloudops_max_replicas}"
            )
        apps_v1, _ = self._ensure_clients()
        await self._run(
            apps_v1.read_namespaced_deployment,
            name=name,
            namespace=self._namespace,
        )
        patched = await self._run(
            apps_v1.patch_namespaced_deployment_scale,
            name=name,
            namespace=self._namespace,
            body={"spec": {"replicas": replicas}},
        )
        # Re-read deployment for full summary status
        _ = patched
        updated = await self._run(
            apps_v1.read_namespaced_deployment,
            name=name,
            namespace=self._namespace,
        )
        return self._map_deployment(updated)

    async def get_deployment_logs(
        self, name: str, pod_name: str | None = None, tail_lines: int = 100
    ) -> dict[str, Any]:
        if tail_lines < 1 or tail_lines > 500:
            raise ValidationError("tail_lines must be between 1 and 500")
        apps_v1, core_v1 = self._ensure_clients()
        dep = await self._run(
            apps_v1.read_namespaced_deployment,
            name=name,
            namespace=self._namespace,
        )
        match_labels = (
            dep.spec.selector.match_labels
            if dep.spec and dep.spec.selector and dep.spec.selector.match_labels
            else {"app.kubernetes.io/name": name}
        )
        label_selector = ",".join(f"{k}={v}" for k, v in match_labels.items())
        pod_list = await self._run(
            core_v1.list_namespaced_pod,
            namespace=self._namespace,
            label_selector=label_selector,
        )
        available_pods = [p.metadata.name for p in pod_list.items if p.metadata and p.metadata.name]
        if not available_pods:
            raise NotFoundError(f"No pods found for deployment '{name}'")

        selected_pod = pod_name or available_pods[0]
        if selected_pod not in available_pods:
            raise NotFoundError(
                f"Pod '{selected_pod}' does not belong to deployment '{name}'"
            )

        raw_logs = await self._run(
            core_v1.read_namespaced_pod_log,
            name=selected_pod,
            namespace=self._namespace,
            tail_lines=tail_lines,
            _request_timeout=int(self._settings.k8s_timeout_seconds),
        )
        return {
            "deployment": name,
            "pod": selected_pod,
            "available_pods": available_pods,
            "tail_lines": tail_lines,
            "logs": mask_sensitive_text(raw_logs or ""),
        }

    async def rollback_deployment(self, name: str) -> DeploymentSummary:
        apps_v1, _ = self._ensure_clients()
        dep = await self._run(
            apps_v1.read_namespaced_deployment,
            name=name,
            namespace=self._namespace,
        )
        dep_uid = dep.metadata.uid if dep.metadata else None
        current_rev_str = (
            (dep.metadata.annotations or {}).get(REVISION_ANNOTATION)
            if dep.metadata
            else None
        )
        current_rev = (
            int(current_rev_str)
            if current_rev_str and current_rev_str.isdigit()
            else None
        )

        rs_list = await self._run(
            apps_v1.list_namespaced_replica_set,
            namespace=self._namespace,
        )
        owned_revisions: list[tuple[int, client.V1ReplicaSet]] = []
        for rs in rs_list.items:
            owners = (rs.metadata.owner_references or []) if rs.metadata else []
            if not any(owner.uid == dep_uid for owner in owners):
                continue
            rev_val = (
                (rs.metadata.annotations or {}).get(REVISION_ANNOTATION)
                if rs.metadata
                else None
            )
            if rev_val and rev_val.isdigit():
                rev_num = int(rev_val)
                if current_rev is None or rev_num < current_rev:
                    owned_revisions.append((rev_num, rs))

        if not owned_revisions:
            raise ConflictError(
                f"No previous verified revision available to roll back '{name}'"
            )

        owned_revisions.sort(key=lambda item: item[0], reverse=True)
        _, previous_rs = owned_revisions[0]
        if not previous_rs.spec or not previous_rs.spec.template:
            raise ConflictError("Previous revision template is unavailable")

        template_dict = apps_v1.api_client.sanitize_for_serialization(
            previous_rs.spec.template
        )
        if isinstance(template_dict, dict):
            meta_dict = template_dict.get("metadata") or {}
            labels_dict = meta_dict.get("labels") or {}
            labels_dict.pop("pod-template-hash", None)

        updated = await self._run(
            apps_v1.patch_namespaced_deployment,
            name=name,
            namespace=self._namespace,
            body={"spec": {"template": template_dict}},
        )
        return self._map_deployment(updated)

    async def delete_deployment(self, name: str) -> None:
        apps_v1, core_v1 = self._ensure_clients()
        dep = await self._run(
            apps_v1.read_namespaced_deployment,
            name=name,
            namespace=self._namespace,
        )
        labels = (dep.metadata.labels or {}) if dep.metadata else {}
        if labels.get(MANAGED_BY_LABEL) != MANAGED_BY_VALUE:
            raise ForbiddenError(
                f"Deployment '{name}' is not managed by {MANAGED_BY_VALUE}"
            )
        await self._run(
            apps_v1.delete_namespaced_deployment,
            name=name,
            namespace=self._namespace,
        )
        try:
            await self._run(
                core_v1.delete_namespaced_service,
                name=name,
                namespace=self._namespace,
            )
        except NotFoundError:
            pass
