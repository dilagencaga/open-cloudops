# Open CloudOps

Open-source web control plane for inspecting LXD instance inventory and safely deploying, scaling, observing, and rolling back containerized workloads on MicroK8s (`cloudops-demo` namespace).

## Screenshots

### Health & In-Memory Operator Auth
![Open CloudOps Health and Authentication](docs/screenshots/01-health-and-auth.png)

### LXD Inventory, Scoped Kubernetes Workloads & Masked Logs
![Open CloudOps Dashboard and Logs](docs/screenshots/02-dashboard-and-logs.png)

## Architecture & Security Boundaries

```text
Browser (React + TypeScript)
  └──► FastAPI /api/v1 (Bearer auth, allowlist validation, log masking, audit, Prometheus /metrics)
         ├──► LXD REST API (read-only instance inventory over mutual TLS)
         └──► Kubernetes API (scoped ServiceAccount + namespaced Role in `cloudops-demo`)
```

### Key Security Controls
- **No Cluster Credentials in Browser:** The React frontend holds the operator Bearer token strictly in memory state (never in `localStorage`, `sessionStorage`, or bundled env vars) and never sees Kubernetes ServiceAccount tokens or LXD TLS certificates.
- **Namespace Isolation ([ADR-002](docs/adr/ADR-002-namespace-isolation-and-rbac.md)):** Kubernetes permissions are enforced at the API server via namespaced `Role` / `RoleBinding` in `cloudops-demo`.
- **Workload Allowlist & Ownership ([ADR-003](docs/adr/ADR-003-api-control-and-gitops-ownership.md)):** Deployments are validated against `CLOUDOPS_ALLOWED_IMAGES` and `CLOUDOPS_MAX_REPLICAS`; `DELETE` is permitted only for workloads labeled `app.kubernetes.io/managed-by: open-cloudops`.
- **Hardened Containers:** Backend runs as non-root (`UID 10001`) with `readOnlyRootFilesystem: true`; frontend uses multi-stage build into `nginxinc/nginx-unprivileged` (`UID 101`) proxying `/api/`, `/healthz`, and `/readyz` on the same origin.

## Hardware & Environment Requirements
- **Tested Workstation Baseline:** Ubuntu 24.04 LTS (native or WSL2 with `systemd=true`), 8 GB+ RAM allocated to Linux/VM, 20 GB+ free disk, MicroK8s `1.35/stable`, LXD `6/stable`, Docker Engine `29.x`, Python `3.12+`, Node `22+`.
- **Non-KVM / WSL2 Architecture Note ([ADR-001](docs/adr/ADR-001-lxd-and-wsl2-runtime.md)):** On hosts without `/dev/kvm` (such as Windows 10 WSL2), MicroK8s runs directly on Ubuntu 24.04 and LXD manages system containers (`cloudops-node-01`) instead of nested KVM VMs. No application code changes are required to run LXD `--vm` instances on KVM-capable hosts.

## Quickstart

### Option A: 10-Second Sandbox Demo (Any OS with Docker, No LXD/MicroK8s Required)
Evaluate the full UI and API contract (`Bearer` auth, allowlist validation, log masking, rollback, and ownership guards) using bounded in-memory demo adapters (`CLOUDOPS_DEMO_MODE=true`, disabled by default):
```bash
CLOUDOPS_API_TOKEN=replace-with-local-token docker compose -f docker-compose.demo.yml up --build
```
Open `http://127.0.0.1:8080` in your browser and sign in with the token you provided.

### Option B: Full Ubuntu 24.04 + LXD + MicroK8s Setup (Single Command)
Review [`infrastructure/bootstrap.sh`](infrastructure/bootstrap.sh) and [`infrastructure/setup-ubuntu.sh`](infrastructure/setup-ubuntu.sh), then run:
```bash
bash infrastructure/bootstrap.sh
```
This installs LXD, MicroK8s, and Docker if needed, applies scoped `cloudops-demo` RBAC, configures loopback-only (`127.0.0.1:8443`) mutual-TLS LXD access, and generates `.env` with a per-host random `CLOUDOPS_API_TOKEN` (`chmod 600`).

### Manual / Local Dev Commands
1. **Apply Kubernetes Namespace & Demo Workload:**
   ```bash
   microk8s kubectl apply -f kubernetes/demo/namespace.yaml
   microk8s kubectl apply -f kubernetes/demo/rbac.yaml
   microk8s kubectl apply -f kubernetes/demo/demo-deployment.yaml
   microk8s kubectl apply -f kubernetes/demo/demo-service.yaml
   ```
2. **Run Backend & Frontend Locally:**
   ```bash
   cd backend
   python3 -m venv .venv && source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   ```bash
   cd frontend
   npm install
   npm run dev
   ```

### 4. Deploy via Helm (`cloudops-system`)
Keep secrets outside Git by creating `open-cloudops-secrets` in the cluster first:
```bash
microk8s kubectl create namespace cloudops-system
microk8s kubectl -n cloudops-system create secret generic open-cloudops-secrets \
  --from-literal=CLOUDOPS_API_TOKEN=replace-with-strong-token

microk8s helm lint helm/open-cloudops
microk8s helm upgrade --install open-cloudops helm/open-cloudops -n cloudops-system
```

## API Contract (`/api/v1`)

| Method & Path | Purpose | Auth |
|---|---|---|
| `GET /healthz` | Liveness probe | Public |
| `GET /readyz` | Readiness check (`kubernetes`, `lxd`) | Public |
| `GET /metrics` | Prometheus metrics (`cloudops_http_*`) | Public |
| `GET /api/v1/instances` | Read-only LXD instance inventory | Bearer |
| `GET /api/v1/deployments` | List deployments in `cloudops-demo` | Bearer |
| `POST /api/v1/deployments` | Create allowlisted deployment + Service (`201`) | Bearer |
| `PATCH /api/v1/deployments/{name}/scale` | Scale replicas (`0..CLOUDOPS_MAX_REPLICAS`) | Bearer |
| `GET /api/v1/deployments/{name}/logs` | Masked pod logs (`pod`, `tail_lines`) | Bearer |
| `POST /api/v1/deployments/{name}/rollback` | Roll back to previous ReplicaSet (`409` if none) | Bearer |
| `DELETE /api/v1/deployments/{name}` | Delete platform-managed workload (`204` / `403`) | Bearer |

All error responses follow `{ "error": { "code", "message", "request_id" } }` without leaking stack traces or secrets.

## Verification, Security & Benchmarks
- **Testing, Accessibility & k6 Report:** [docs/testing-and-benchmarks.md](docs/testing-and-benchmarks.md)
- **Security Scan Report (Trivy & RBAC):** [docs/security-report.md](docs/security-report.md)
- **Engineering Case Study:** [docs/technical-article.md](docs/technical-article.md)
- **Demo Walkthrough & Interview Prep:** [docs/demo-guide.md](docs/demo-guide.md), [docs/interview-prep.md](docs/interview-prep.md)
- **Observability Assets:** [monitoring/prometheus.yml](monitoring/prometheus.yml) and [monitoring/grafana-dashboard.json](monitoring/grafana-dashboard.json)
- **Architecture Decision Records:** [ADR-001](docs/adr/ADR-001-lxd-and-wsl2-runtime.md), [ADR-002](docs/adr/ADR-002-namespace-isolation-and-rbac.md), [ADR-003](docs/adr/ADR-003-api-control-and-gitops-ownership.md)

## Known Limitations & Roadmap
- **Authentication:** `v0.1.0` uses a single server-validated Bearer token in memory; OIDC/RBAC multi-user login is planned post-MVP.
- **Persistent Audit Log:** Audit events are currently emitted to structured backend logs; PostgreSQL persistence is deferred beyond `v0.1.0`.
- **IaC / GitOps:** Terraform LXD provisioning, Ansible playbooks, and Argo CD platform sync are deferred beyond `v0.1.0` (see [ADR-003](docs/adr/ADR-003-api-control-and-gitops-ownership.md)).
- **Upstream Contribution (`canonical/lxd-ui`):** **Merged** PR https://github.com/canonical/lxd-ui/pull/2534 (`canonical:main` commit `8f8b5bc`, relates to `canonical/lxd-ui#1453`). Details in [docs/lxd-ui-contribution.md](docs/lxd-ui-contribution.md).

## License
Licensed under the [Apache License 2.0](LICENSE).
