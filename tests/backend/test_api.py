from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UpstreamUnavailableError,
    ValidationError,
)
from app.main import create_app
from app.schemas import DeploymentSummary, InstanceSummary
from app.security import mask_sensitive_text


class FakeLXDAdapter:
    def __init__(self, ready: bool = True, fail_list: bool = False) -> None:
        self.ready = ready
        self.fail_list = fail_list

    async def check_ready(self) -> bool:
        return self.ready

    async def list_instances(self) -> list[InstanceSummary]:
        if self.fail_list:
            raise UpstreamUnavailableError("Unable to reach LXD API over TLS")
        return [
            InstanceSummary(
                name="cloudops-node-01",
                status="Running",
                type="container",
                architecture="x86_64",
                cpu_limit="1",
                memory_limit="1GB",
                ipv4=["10.10.10.12"],
                created_at="2026-12-16T14:59:00Z",
            )
        ]


class FakeK8sAdapter:
    def __init__(
        self,
        ready: bool = True,
        fail_timeout: bool = False,
        has_previous_revision: bool = True,
        managed: bool = True,
    ) -> None:
        self.ready = ready
        self.fail_timeout = fail_timeout
        self.has_previous_revision = has_previous_revision
        self.managed = managed
        self.deployments = {
            "demo-nginx": DeploymentSummary(
                name="demo-nginx",
                namespace="cloudops-demo",
                image="nginx:1.27.3-alpine",
                desired_replicas=2,
                ready_replicas=2,
                available_replicas=2,
                status="Healthy",
                managed_by_platform=managed,
                revision=2 if has_previous_revision else 1,
                created_at="2026-12-16T15:00:00Z",
            )
        }

    async def check_ready(self) -> bool:
        return self.ready

    async def list_deployments(self) -> list[DeploymentSummary]:
        if self.fail_timeout:
            raise UpstreamUnavailableError("Kubernetes API request timed out")
        return list(self.deployments.values())

    async def create_deployment(
        self, name: str, image: str, replicas: int
    ) -> DeploymentSummary:
        if image not in ["nginx:1.27.3-alpine", "hashicorp/http-echo:1.0.0"]:
            raise ValidationError(f"Image '{image}' is not in the allowed image list")
        if replicas < 1 or replicas > 5:
            raise ValidationError("Replicas must be between 1 and 5")
        if name in self.deployments:
            raise ConflictError("Kubernetes resource conflict")
        summary = DeploymentSummary(
            name=name,
            namespace="cloudops-demo",
            image=image,
            desired_replicas=replicas,
            ready_replicas=0,
            available_replicas=0,
            status="Progressing",
            managed_by_platform=True,
            revision=1,
        )
        self.deployments[name] = summary
        return summary

    async def scale_deployment(self, name: str, replicas: int) -> DeploymentSummary:
        if replicas < 0 or replicas > 5:
            raise ValidationError("Replicas must be between 0 and 5")
        if name not in self.deployments:
            raise NotFoundError("Deployment not found")
        dep = self.deployments[name]
        updated = dep.model_copy(
            update={"desired_replicas": replicas, "ready_replicas": replicas}
        )
        self.deployments[name] = updated
        return updated

    async def get_deployment_logs(
        self, name: str, pod_name: str | None = None, tail_lines: int = 100
    ) -> dict:
        if name not in self.deployments:
            raise NotFoundError("Deployment not found")
        raw = (
            "2026-12-16T15:00:01Z INFO starting server\n"
            "Authorization: Bearer top-secret-jwt-123\n"
            "password=supersecret token=abc123\n"
        )
        return {
            "deployment": name,
            "pod": pod_name or f"{name}-pod-1",
            "available_pods": [f"{name}-pod-1"],
            "tail_lines": tail_lines,
            "logs": mask_sensitive_text(raw),
        }

    async def rollback_deployment(self, name: str) -> DeploymentSummary:
        if name not in self.deployments:
            raise NotFoundError("Deployment not found")
        if not self.has_previous_revision:
            raise ConflictError(
                f"No previous verified revision available to roll back '{name}'"
            )
        dep = self.deployments[name]
        return dep.model_copy(update={"revision": (dep.revision or 2) + 1})

    async def delete_deployment(self, name: str) -> None:
        if name not in self.deployments:
            raise NotFoundError("Deployment not found")
        if not self.deployments[name].managed_by_platform:
            raise ForbiddenError(f"Deployment '{name}' is not managed by open-cloudops")
        del self.deployments[name]


def test_healthz_and_readyz(build_client):
    client = build_client(FakeK8sAdapter(ready=True), FakeLXDAdapter(ready=True))
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "X-Request-ID" in res.headers

    ready = client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "kubernetes": "ok", "lxd": "ok"}

    degraded_client = build_client(
        FakeK8sAdapter(ready=True), FakeLXDAdapter(ready=False)
    )
    degraded = degraded_client.get("/readyz")
    assert degraded.status_code == 503
    assert degraded.json()["status"] == "degraded"


def test_auth_required_and_rejected(build_client):
    client = build_client(FakeK8sAdapter(), FakeLXDAdapter())
    no_auth = client.get("/api/v1/instances")
    assert no_auth.status_code == 401
    assert no_auth.json()["error"]["code"] == "UNAUTHORIZED"
    assert "request_id" in no_auth.json()["error"]

    wrong_auth = client.get(
        "/api/v1/deployments", headers={"Authorization": "Bearer wrong-token"}
    )
    assert wrong_auth.status_code == 401

    unconfigured = build_client(FakeK8sAdapter(), FakeLXDAdapter(), token="")
    assert (
        unconfigured.get(
            "/api/v1/deployments", headers={"Authorization": "Bearer anything"}
        ).status_code
        == 401
    )


def test_list_instances_and_upstream_failure(build_client, auth_headers):
    client = build_client(FakeK8sAdapter(), FakeLXDAdapter())
    res = client.get("/api/v1/instances", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "cloudops-node-01"

    failing = build_client(FakeK8sAdapter(), FakeLXDAdapter(fail_list=True))
    err = failing.get("/api/v1/instances", headers=auth_headers)
    assert err.status_code == 503
    assert err.json()["error"]["code"] == "UPSTREAM_UNAVAILABLE"


def test_deployment_lifecycle_and_validation(build_client, auth_headers):
    client = build_client(FakeK8sAdapter(), FakeLXDAdapter())

    # List existing
    listed = client.get("/api/v1/deployments", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()["namespace"] == "cloudops-demo"

    # Invalid DNS-1123 name -> 422
    bad_name = client.post(
        "/api/v1/deployments",
        headers=auth_headers,
        json={"name": "Invalid_Name", "image": "nginx:1.27.3-alpine", "replicas": 1},
    )
    assert bad_name.status_code == 422
    assert bad_name.json()["error"]["code"] == "VALIDATION_ERROR"

    # Disallowed image -> 400
    bad_img = client.post(
        "/api/v1/deployments",
        headers=auth_headers,
        json={"name": "web-app", "image": "ubuntu:latest", "replicas": 1},
    )
    assert bad_img.status_code == 400

    # Replicas exceeding cap -> 400
    bad_rep = client.post(
        "/api/v1/deployments",
        headers=auth_headers,
        json={"name": "web-app", "image": "nginx:1.27.3-alpine", "replicas": 10},
    )
    assert bad_rep.status_code == 400

    # Valid create -> 201
    created = client.post(
        "/api/v1/deployments",
        headers=auth_headers,
        json={"name": "web-app", "image": "nginx:1.27.3-alpine", "replicas": 2},
    )
    assert created.status_code == 201
    assert created.json()["action"] == "create"
    assert created.json()["operation_id"]

    # Duplicate create -> 409
    dup = client.post(
        "/api/v1/deployments",
        headers=auth_headers,
        json={"name": "web-app", "image": "nginx:1.27.3-alpine", "replicas": 1},
    )
    assert dup.status_code == 409

    # Scale -> 200
    scaled = client.patch(
        "/api/v1/deployments/web-app/scale",
        headers=auth_headers,
        json={"replicas": 3},
    )
    assert scaled.status_code == 200
    assert scaled.json()["deployment"]["desired_replicas"] == 3

    # Logs with secret masking -> 200
    logs = client.get("/api/v1/deployments/web-app/logs", headers=auth_headers)
    assert logs.status_code == 200
    text = logs.json()["logs"]
    assert "top-secret-jwt-123" not in text
    assert "supersecret" not in text
    assert "abc123" not in text
    assert "[REDACTED]" in text

    # Rollback -> 200
    rb = client.post("/api/v1/deployments/web-app/rollback", headers=auth_headers)
    assert rb.status_code == 200
    assert rb.json()["action"] == "rollback"

    # Delete -> 204
    deleted = client.delete("/api/v1/deployments/web-app", headers=auth_headers)
    assert deleted.status_code == 204


def test_missing_resource_conflict_forbidden_and_timeout(build_client, auth_headers):
    # Missing resource -> 404
    client = build_client(FakeK8sAdapter(), FakeLXDAdapter())
    missing = client.patch(
        "/api/v1/deployments/ghost/scale",
        headers=auth_headers,
        json={"replicas": 1},
    )
    assert missing.status_code == 404

    # No previous revision -> 409
    no_rev_client = build_client(
        FakeK8sAdapter(has_previous_revision=False), FakeLXDAdapter()
    )
    conflict = no_rev_client.post(
        "/api/v1/deployments/demo-nginx/rollback", headers=auth_headers
    )
    assert conflict.status_code == 409

    # Unmanaged deployment delete -> 403
    unmanaged_client = build_client(FakeK8sAdapter(managed=False), FakeLXDAdapter())
    forbidden = unmanaged_client.delete(
        "/api/v1/deployments/demo-nginx", headers=auth_headers
    )
    assert forbidden.status_code == 403

    # Upstream timeout -> 503
    timeout_client = build_client(
        FakeK8sAdapter(fail_timeout=True), FakeLXDAdapter()
    )
    timeout_res = timeout_client.get("/api/v1/deployments", headers=auth_headers)
    assert timeout_res.status_code == 503


def test_env_allowed_images_csv_and_request_id_propagation(monkeypatch, build_client):
    monkeypatch.setenv("CLOUDOPS_ALLOWED_IMAGES", "nginx:1.27.3-alpine, http-echo:1.0.0")
    parsed = Settings(_env_file=None)
    assert parsed.cloudops_allowed_images == ["nginx:1.27.3-alpine", "http-echo:1.0.0"]

    client = build_client(FakeK8sAdapter(), FakeLXDAdapter())
    res = client.get("/healthz", headers={"X-Request-ID": "trace-abc-123"})
    assert res.status_code == 200
    assert res.headers["X-Request-ID"] == "trace-abc-123"


def test_demo_mode_defaults_false_and_enforces_auth_and_boundaries():
    default_settings = Settings(_env_file=None)
    assert default_settings.cloudops_demo_mode is False

    get_settings.cache_clear()
    demo_settings = Settings(
        _env_file=None,
        cloudops_demo_mode=True,
        cloudops_demo_max_deployments=3,
        cloudops_api_token="demo-mode-token",
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: demo_settings
    client = TestClient(app)

    # Auth is still strictly enforced in demo mode
    assert client.get("/api/v1/deployments").status_code == 401
    headers = {"Authorization": "Bearer demo-mode-token"}

    ready = client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "kubernetes": "ok", "lxd": "ok"}

    instances = client.get("/api/v1/instances", headers=headers)
    assert instances.status_code == 200
    assert instances.json()["total"] == 2

    # External workload cannot be deleted (403)
    assert (
        client.delete("/api/v1/deployments/system-probe", headers=headers).status_code
        == 403
    )

    # Create within demo cap -> 201; exceeding cap (3 total) -> 409
    created = client.post(
        "/api/v1/deployments",
        headers=headers,
        json={"name": "sandbox-app", "image": "nginx:1.27.3-alpine", "replicas": 1},
    )
    assert created.status_code == 201

    capped = client.post(
        "/api/v1/deployments",
        headers=headers,
        json={"name": "extra-app", "image": "nginx:1.27.3-alpine", "replicas": 1},
    )
    assert capped.status_code == 409

    # Logs are masked even in demo mode
    logs = client.get("/api/v1/deployments/sandbox-app/logs", headers=headers)
    assert logs.status_code == 200
    assert "[REDACTED]" in logs.json()["logs"]
    assert "demo-ephemeral-token-example" not in logs.json()["logs"]

    # Rollback with only 1 revision -> 409; pre-seeded demo-nginx (rev 2) -> 200
    assert (
        client.post(
            "/api/v1/deployments/sandbox-app/rollback", headers=headers
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/deployments/demo-nginx/rollback", headers=headers
        ).status_code
        == 200
    )

    # Clean delete of created workload -> 204
    assert (
        client.delete("/api/v1/deployments/sandbox-app", headers=headers).status_code
        == 204
    )
