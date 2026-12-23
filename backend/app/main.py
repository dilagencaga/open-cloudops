import logging
import time
import uuid

from fastapi import Depends, FastAPI, Query, Request, Response, status
from fastapi.exceptions import RequestValidationError
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

from app.adapters.demo import DemoKubernetesAdapter, DemoLXDAdapter
from app.adapters.k8s import KubernetesAdapter
from app.adapters.lxd import LXDAdapter
from app.config import Settings, get_settings
from app.errors import (
    CloudOpsError,
    cloudops_error_handler,
    unhandled_error_handler,
    validation_error_handler,
)
from app.schemas import (
    CreateDeploymentRequest,
    DeploymentActionResponse,
    DeploymentListResponse,
    DeploymentLogsResponse,
    HealthResponse,
    InstanceListResponse,
    ReadinessResponse,
    ScaleDeploymentRequest,
)
from app.security import record_audit_event, require_auth

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

REQUEST_COUNT = Counter(
    "cloudops_http_requests_total",
    "Total HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "cloudops_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "path"],
)


def get_lxd_adapter(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> LXDAdapter | DemoLXDAdapter:
    if settings.cloudops_demo_mode:
        if not hasattr(request.app.state, "demo_lxd"):
            request.app.state.demo_lxd = DemoLXDAdapter(settings)
        return request.app.state.demo_lxd
    return LXDAdapter(settings)


def get_k8s_adapter(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> KubernetesAdapter | DemoKubernetesAdapter:
    if settings.cloudops_demo_mode:
        if not hasattr(request.app.state, "demo_k8s"):
            request.app.state.demo_k8s = DemoKubernetesAdapter(settings)
        return request.app.state.demo_k8s
    return KubernetesAdapter(settings)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Scoped FastAPI control plane for LXD inventory and MicroK8s workloads."
        ),
    )

    app.add_exception_handler(CloudOpsError, cloudops_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(Exception, unhandled_error_handler)

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = request_id
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        route = request.scope.get("route")
        path_label = route.path if route else request.url.path
        if path_label != "/metrics":
            REQUEST_COUNT.labels(
                method=request.method,
                path=path_label,
                status=str(response.status_code),
            ).inc()
            REQUEST_LATENCY.labels(method=request.method, path=path_label).observe(
                elapsed
            )
        response.headers["X-Request-ID"] = request_id
        return response

    @app.get("/healthz", response_model=HealthResponse, tags=["Health"])
    async def healthz(cfg: Settings = Depends(get_settings)) -> HealthResponse:
        return HealthResponse(
            status="ok", service=cfg.app_name, version=cfg.app_version
        )

    @app.get("/readyz", response_model=ReadinessResponse, tags=["Health"])
    async def readyz(
        response: Response,
        k8s: KubernetesAdapter = Depends(get_k8s_adapter),
        lxd: LXDAdapter = Depends(get_lxd_adapter),
    ) -> ReadinessResponse:
        k8s_ok = await k8s.check_ready()
        lxd_ok = await lxd.check_ready()
        if not (k8s_ok and lxd_ok):
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(
            status="ready" if (k8s_ok and lxd_ok) else "degraded",
            kubernetes="ok" if k8s_ok else "unreachable",
            lxd="ok" if lxd_ok else "unreachable",
        )

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get(
        "/api/v1/instances",
        response_model=InstanceListResponse,
        tags=["LXD"],
    )
    async def list_instances(
        _actor: str = Depends(require_auth),
        cfg: Settings = Depends(get_settings),
        lxd: LXDAdapter = Depends(get_lxd_adapter),
    ) -> InstanceListResponse:
        items = await lxd.list_instances()
        return InstanceListResponse(
            items=items, project=cfg.lxd_project, total=len(items)
        )

    @app.get(
        "/api/v1/deployments",
        response_model=DeploymentListResponse,
        tags=["Kubernetes"],
    )
    async def list_deployments(
        _actor: str = Depends(require_auth),
        cfg: Settings = Depends(get_settings),
        k8s: KubernetesAdapter = Depends(get_k8s_adapter),
    ) -> DeploymentListResponse:
        items = await k8s.list_deployments()
        return DeploymentListResponse(
            items=items, namespace=cfg.kube_namespace, total=len(items)
        )

    @app.post(
        "/api/v1/deployments",
        response_model=DeploymentActionResponse,
        status_code=status.HTTP_201_CREATED,
        tags=["Kubernetes"],
    )
    async def create_deployment(
        payload: CreateDeploymentRequest,
        request: Request,
        actor: str = Depends(require_auth),
        k8s: KubernetesAdapter = Depends(get_k8s_adapter),
    ) -> DeploymentActionResponse:
        deployment = await k8s.create_deployment(
            name=payload.name, image=payload.image, replicas=payload.replicas
        )
        op_id = str(uuid.uuid4())
        record_audit_event(
            request_id=request.state.request_id,
            actor=actor,
            action="create_deployment",
            resource=f"{deployment.namespace}/{deployment.name}",
            outcome="success",
            detail=f"image={payload.image} replicas={payload.replicas}",
        )
        return DeploymentActionResponse(
            operation_id=op_id, action="create", deployment=deployment
        )

    @app.patch(
        "/api/v1/deployments/{name}/scale",
        response_model=DeploymentActionResponse,
        tags=["Kubernetes"],
    )
    async def scale_deployment(
        name: str,
        payload: ScaleDeploymentRequest,
        request: Request,
        actor: str = Depends(require_auth),
        k8s: KubernetesAdapter = Depends(get_k8s_adapter),
    ) -> DeploymentActionResponse:
        deployment = await k8s.scale_deployment(name=name, replicas=payload.replicas)
        op_id = str(uuid.uuid4())
        record_audit_event(
            request_id=request.state.request_id,
            actor=actor,
            action="scale_deployment",
            resource=f"{deployment.namespace}/{deployment.name}",
            outcome="success",
            detail=f"replicas={payload.replicas}",
        )
        return DeploymentActionResponse(
            operation_id=op_id, action="scale", deployment=deployment
        )

    @app.get(
        "/api/v1/deployments/{name}/logs",
        response_model=DeploymentLogsResponse,
        tags=["Kubernetes"],
    )
    async def get_deployment_logs(
        name: str,
        pod: str | None = Query(default=None),
        tail_lines: int = Query(default=100, ge=1, le=500),
        _actor: str = Depends(require_auth),
        k8s: KubernetesAdapter = Depends(get_k8s_adapter),
    ) -> DeploymentLogsResponse:
        result = await k8s.get_deployment_logs(
            name=name, pod_name=pod, tail_lines=tail_lines
        )
        return DeploymentLogsResponse(**result)

    @app.post(
        "/api/v1/deployments/{name}/rollback",
        response_model=DeploymentActionResponse,
        tags=["Kubernetes"],
    )
    async def rollback_deployment(
        name: str,
        request: Request,
        actor: str = Depends(require_auth),
        k8s: KubernetesAdapter = Depends(get_k8s_adapter),
    ) -> DeploymentActionResponse:
        deployment = await k8s.rollback_deployment(name=name)
        op_id = str(uuid.uuid4())
        record_audit_event(
            request_id=request.state.request_id,
            actor=actor,
            action="rollback_deployment",
            resource=f"{deployment.namespace}/{deployment.name}",
            outcome="success",
        )
        return DeploymentActionResponse(
            operation_id=op_id, action="rollback", deployment=deployment
        )

    @app.delete(
        "/api/v1/deployments/{name}",
        status_code=status.HTTP_204_NO_CONTENT,
        tags=["Kubernetes"],
    )
    async def delete_deployment(
        name: str,
        request: Request,
        actor: str = Depends(require_auth),
        k8s: KubernetesAdapter = Depends(get_k8s_adapter),
    ) -> Response:
        await k8s.delete_deployment(name=name)
        record_audit_event(
            request_id=request.state.request_id,
            actor=actor,
            action="delete_deployment",
            resource=name,
            outcome="success",
        )
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return app


app = create_app()
