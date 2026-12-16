# Open CloudOps

Open-source web control plane for inspecting LXD inventory and safely deploying, scaling, observing, and rolling back containerized workloads on MicroK8s (`cloudops-demo` namespace).

> **Project Status:** Active 12-day MVP build (`v0.1.0` in progress).

## Architecture Overview

```text
Browser (React + TypeScript)
  └──► FastAPI (/api/v1: auth, validation, RBAC boundary, audit)
         ├──► LXD REST API (read-only instance inventory over TLS)
         └──► Kubernetes API (scoped ServiceAccount in `cloudops-demo` namespace)
```

### Security Boundaries
- The browser never receives Kubernetes tokens or LXD client certificates; all control-plane calls go through FastAPI.
- Kubernetes permissions are restricted via namespaced `Role` / `RoleBinding` to `cloudops-demo`.
- Deployments validate against an explicit image allowlist and replica cap.

## Repository Structure

```text
open-cloudops/
├── backend/app/            # FastAPI control plane & LXD/K8s adapters
├── frontend/src/           # Accessible React + TypeScript UI
├── infrastructure/         # Host/WSL2/LXD/MicroK8s setup scripts & notes
├── helm/open-cloudops/     # Helm chart for deploying the platform
├── kubernetes/demo/        # Demo workload manifests (cloudops-demo)
├── monitoring/             # Prometheus & Grafana dashboards
├── tests/                  # Pytest, Playwright + axe-core, and k6 tests
├── docs/adr/               # Architecture Decision Records (ADR-001..003+)
├── .github/workflows/      # CI/CD pipelines (lint, test, Trivy, Gitleaks, GHCR)
└── docker-compose.yml      # Local development composition
```

## Quickstart (Days 1–2 Infrastructure Ready)
1. Provision an Ubuntu 24.04 environment (native Ubuntu with KVM, or Windows WSL2 Ubuntu 24.04 with `systemd=true`).
   - **Architecture Note (Non-KVM / WSL2 Fallback):** On hosts without `/dev/kvm` (such as Windows 10 WSL2), MicroK8s runs directly on Ubuntu 24.04 and LXD manages system containers (`cloudops-node-01`) instead of nested KVM VMs. See [ADR-001](docs/adr/ADR-001-lxd-and-wsl2-runtime.md) and [`infrastructure/setup-ubuntu.sh`](infrastructure/setup-ubuntu.sh).
2. Copy `.env.example` to `.env` and configure local endpoints and token.
3. Run backend (`uvicorn app.main:app --reload`) and frontend (`npm run dev`).

## Documentation & Governance
- [Architecture Decisions](docs/adr/)
- [Contributing](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)
- [Changelog](CHANGELOG.md)
- [License](LICENSE) (Apache-2.0)
