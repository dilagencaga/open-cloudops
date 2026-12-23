# Changelog

All notable changes to Open CloudOps will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.1] - 2026-12-23
### Added
- Optional bounded `CLOUDOPS_DEMO_MODE=true` (defaults to `false`) with `docker-compose.demo.yml` for zero-dependency evaluation on macOS/Windows without LXD/MicroK8s, keeping Bearer auth, allowlists, log masking, and ownership guards active.
- Idempotent single-command `infrastructure/bootstrap.sh` generating loopback-only LXD TLS certs, scoped `cloudops-demo` kubeconfig, and per-host random `CLOUDOPS_API_TOKEN`.
- GHCR `:latest` and semver tag publishing in `.github/workflows/ci.yml` (`v0.1.1` chart alignment) and loopback port binding in Compose files.

## [0.1.0] - 2026-12-16
### Added
- Reproducible Ubuntu 24.04 setup script (`infrastructure/setup-ubuntu.sh`) for LXD, MicroK8s, and Docker Engine.
- Scoped Kubernetes manifests and namespaced RBAC for `cloudops-demo` (`kubernetes/demo/`).
- FastAPI control plane (`backend/app/`) with Bearer auth, allowlist validation, log secret masking, request ID tracing, Prometheus `/metrics`, read-only LXD TLS adapter, and scoped Kubernetes adapter.
- Accessible React + TypeScript dashboard (`frontend/src/`) with in-memory token session, deploy/scale/logs/rollback/delete confirmation modal, and Vite/Nginx same-origin proxying.
- Multi-stage non-root Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`), `docker-compose.yml`, and Helm chart (`helm/open-cloudops/`).
- GitHub Actions CI/security workflow (`.github/workflows/ci.yml`), Prometheus/Grafana configs (`monitoring/`), Pytest unit tests, Playwright + `axe-core` E2E tests, and `k6` performance benchmark.
- Architecture Decision Records (`ADR-001`, `ADR-002`, `ADR-003`), testing/benchmark report, and Trivy security report.
