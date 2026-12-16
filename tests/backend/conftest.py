import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app, get_k8s_adapter, get_lxd_adapter


def make_test_settings(token: str = "test-secret-token") -> Settings:
    return Settings(
        cloudops_api_token=token,
        kube_namespace="cloudops-demo",
        cloudops_allowed_images=[
            "nginx:1.27.3-alpine",
            "hashicorp/http-echo:1.0.0",
        ],
        cloudops_max_replicas=5,
        lxd_api_url="https://127.0.0.1:8443",
        lxd_project="default",
    )


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": "Bearer test-secret-token"}


@pytest.fixture
def build_client():
    def _builder(
        k8s_adapter,
        lxd_adapter,
        token: str = "test-secret-token",
        raise_server_exceptions: bool = True,
    ) -> TestClient:
        get_settings.cache_clear()
        settings = make_test_settings(token=token)
        app = create_app()
        app.dependency_overrides[get_settings] = lambda: settings
        app.dependency_overrides[get_k8s_adapter] = lambda: k8s_adapter
        app.dependency_overrides[get_lxd_adapter] = lambda: lxd_adapter
        return TestClient(app, raise_server_exceptions=raise_server_exceptions)

    return _builder
