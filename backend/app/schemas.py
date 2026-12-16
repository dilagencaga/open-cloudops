import re

from pydantic import BaseModel, Field, field_validator

DNS_1123_LABEL_RE = re.compile(r"^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$")


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ReadinessResponse(BaseModel):
    status: str
    kubernetes: str
    lxd: str


class InstanceSummary(BaseModel):
    name: str
    status: str
    type: str
    architecture: str | None = None
    cpu_limit: str | None = None
    memory_limit: str | None = None
    ipv4: list[str] = Field(default_factory=list)
    created_at: str | None = None


class InstanceListResponse(BaseModel):
    items: list[InstanceSummary]
    project: str
    total: int


class DeploymentSummary(BaseModel):
    name: str
    namespace: str
    image: str
    desired_replicas: int
    ready_replicas: int
    available_replicas: int
    status: str
    managed_by_platform: bool
    revision: int | None = None
    created_at: str | None = None


class DeploymentListResponse(BaseModel):
    items: list[DeploymentSummary]
    namespace: str
    total: int


class CreateDeploymentRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=63)
    image: str = Field(..., min_length=1, max_length=255)
    replicas: int = Field(default=1, ge=1)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not DNS_1123_LABEL_RE.match(value):
            raise ValueError(
                "Deployment name must be lowercase alphanumeric or '-' (DNS-1123 label)"
            )
        return value


class ScaleDeploymentRequest(BaseModel):
    replicas: int = Field(..., ge=0)


class DeploymentActionResponse(BaseModel):
    operation_id: str
    action: str
    deployment: DeploymentSummary


class DeploymentLogsResponse(BaseModel):
    deployment: str
    pod: str
    available_pods: list[str]
    tail_lines: int
    logs: str
