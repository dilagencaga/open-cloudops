from functools import lru_cache
from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Open CloudOps API"
    app_version: str = "0.1.1"
    app_env: str = "development"
    log_level: str = "INFO"
    cloudops_demo_mode: bool = False
    cloudops_demo_max_deployments: int = 15

    cloudops_api_token: str = ""

    kube_namespace: str = "cloudops-demo"
    kubeconfig_path: str | None = None
    cloudops_allowed_images: Annotated[list[str], NoDecode] = [
        "nginx:1.27.3-alpine",
        "nginx:1.27-alpine",
        "hashicorp/http-echo:1.0.0",
    ]
    cloudops_max_replicas: int = 5
    k8s_timeout_seconds: float = 10.0

    lxd_api_url: str = "https://127.0.0.1:8443"
    lxd_project: str = "default"
    lxd_verify_tls: bool = True
    lxd_ca_cert_path: str | None = None
    lxd_client_cert_path: str | None = None
    lxd_client_key_path: str | None = None
    lxd_timeout_seconds: float = 5.0

    @field_validator("cloudops_allowed_images", mode="before")
    @classmethod
    def parse_allowed_images(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
