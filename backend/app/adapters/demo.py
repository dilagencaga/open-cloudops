from datetime import datetime, timezone
from typing import Any

from app.adapters.validation import (
    validate_create_params,
    validate_scale_params,
    validate_tail_lines,
)
from app.config import Settings
from app.errors import ConflictError, ForbiddenError, NotFoundError
from app.schemas import DeploymentSummary, InstanceSummary
from app.security import mask_sensitive_text


class DemoLXDAdapter:
    """In-memory read-only LXD adapter for CLOUDOPS_DEMO_MODE."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def check_ready(self) -> bool:
        return True

    async def list_instances(self) -> list[InstanceSummary]:
        return [
            InstanceSummary(
                name="cloudops-node-01",
                status="Running",
                type="container",
                architecture="x86_64",
                cpu_limit="1",
                memory_limit="1GB",
                ipv4=["10.134.119.173"],
                created_at="2026-12-16T14:59:23Z",
            ),
            InstanceSummary(
                name="cloudops-worker-02",
                status="Running",
                type="container",
                architecture="x86_64",
                cpu_limit="2",
                memory_limit="2GB",
                ipv4=["10.134.119.184"],
                created_at="2026-12-16T15:10:00Z",
            ),
        ]


class DemoKubernetesAdapter:
    """Bounded in-memory Kubernetes adapter for CLOUDOPS_DEMO_MODE."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._namespace = settings.kube_namespace
        now = datetime.now(timezone.utc).isoformat()
        self._deployments: dict[str, DeploymentSummary] = {
            "demo-nginx": DeploymentSummary(
                name="demo-nginx",
                namespace=self._namespace,
                image="nginx:1.27.3-alpine",
                desired_replicas=2,
                ready_replicas=2,
                available_replicas=2,
                status="Healthy",
                managed_by_platform=True,
                revision=2,
                created_at=now,
            ),
            "system-probe": DeploymentSummary(
                name="system-probe",
                namespace=self._namespace,
                image="hashicorp/http-echo:1.0.0",
                desired_replicas=1,
                ready_replicas=1,
                available_replicas=1,
                status="Healthy",
                managed_by_platform=False,
                revision=1,
                created_at=now,
            ),
        }
        self._revisions: dict[str, list[str]] = {
            "demo-nginx": ["nginx:1.27.2-alpine", "nginx:1.27.3-alpine"],
            "system-probe": ["hashicorp/http-echo:1.0.0"],
        }

    async def check_ready(self) -> bool:
        return True

    async def list_deployments(self) -> list[DeploymentSummary]:
        return list(self._deployments.values())

    async def create_deployment(
        self, name: str, image: str, replicas: int
    ) -> DeploymentSummary:
        validate_create_params(self._settings, image, replicas)
        if name in self._deployments:
            raise ConflictError("Kubernetes resource conflict")
        if len(self._deployments) >= self._settings.cloudops_demo_max_deployments:
            raise ConflictError(
                f"Demo deployment limit ({self._settings.cloudops_demo_max_deployments}) reached"
            )
        summary = DeploymentSummary(
            name=name,
            namespace=self._namespace,
            image=image,
            desired_replicas=replicas,
            ready_replicas=replicas,
            available_replicas=replicas,
            status="Healthy",
            managed_by_platform=True,
            revision=1,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._deployments[name] = summary
        self._revisions[name] = [image]
        return summary

    async def scale_deployment(self, name: str, replicas: int) -> DeploymentSummary:
        validate_scale_params(self._settings, replicas)
        if name not in self._deployments:
            raise NotFoundError("Deployment not found")
        dep = self._deployments[name]
        updated = dep.model_copy(
            update={
                "desired_replicas": replicas,
                "ready_replicas": replicas,
                "available_replicas": replicas,
                "status": "ScaledToZero" if replicas == 0 else "Healthy",
            }
        )
        self._deployments[name] = updated
        return updated

    async def get_deployment_logs(
        self, name: str, pod_name: str | None = None, tail_lines: int = 100
    ) -> dict[str, Any]:
        validate_tail_lines(tail_lines)
        if name not in self._deployments:
            raise NotFoundError("Deployment not found")
        dep = self._deployments[name]
        pod_count = max(1, dep.desired_replicas)
        available_pods = [f"{name}-demo-{idx + 1}" for idx in range(pod_count)]
        selected_pod = pod_name or available_pods[0]
        if selected_pod not in available_pods:
            raise NotFoundError(
                f"Pod '{selected_pod}' does not belong to deployment '{name}'"
            )
        now = datetime.now(timezone.utc).strftime("%Y/%m/%d %H:%M:%S")
        port = 5678 if "http-echo" in dep.image else 80
        sample_lines = [
            f"{now} [INFO] {selected_pod} starting {dep.image} in sandbox demo mode",
            f"{now} [INFO] listening on :{port} (replicas={dep.desired_replicas})",
            f"{now} [INFO] Authorization: Bearer demo-ephemeral-token-example",
            f"{now} [INFO] GET /healthz 200 OK",
        ]
        raw = "\n".join(sample_lines[-tail_lines:])
        return {
            "deployment": name,
            "pod": selected_pod,
            "available_pods": available_pods,
            "tail_lines": tail_lines,
            "logs": mask_sensitive_text(raw),
        }

    async def rollback_deployment(self, name: str) -> DeploymentSummary:
        if name not in self._deployments:
            raise NotFoundError("Deployment not found")
        history = self._revisions.get(name, [])
        if len(history) < 2:
            raise ConflictError(
                f"No previous verified revision available to roll back '{name}'"
            )
        dep = self._deployments[name]
        prev_image = history[-2]
        history.append(prev_image)
        updated = dep.model_copy(
            update={
                "image": prev_image,
                "revision": (dep.revision or len(history) - 1) + 1,
                "status": "Healthy",
            }
        )
        self._deployments[name] = updated
        return updated

    async def delete_deployment(self, name: str) -> None:
        if name not in self._deployments:
            raise NotFoundError("Deployment not found")
        if not self._deployments[name].managed_by_platform:
            raise ForbiddenError(
                f"Deployment '{name}' is not managed by open-cloudops"
            )
        del self._deployments[name]
        self._revisions.pop(name, None)
