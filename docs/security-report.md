# Security Scan & Hardening Report

## 1. Trivy Vulnerability & Secret Scans (`trivy 0.77.0`)
Scans were run with `--severity CRITICAL,HIGH --ignore-unfixed`:

| Target | Initial Scan | Remediation Applied | Final Scan |
|---|---|---|---|
| Filesystem (`backend/requirements.txt`, `frontend/package-lock.json`) | `0` CRITICAL / `0` HIGH / `0` secrets | — | `0` CRITICAL / `0` HIGH / `0` secrets |
| `open-cloudops-backend:dev` (OS: Debian 13.8) | `11` HIGH (`0` CRITICAL) in base OS packages; `3` HIGH in `starlette 0.41.3` | Added `apt-get upgrade -y` in `backend/Dockerfile`; upgraded `fastapi` to `0.168.1` (`starlette 1.10.0`) | `0` CRITICAL / `0` HIGH / `0` secrets |
| `open-cloudops-frontend:dev` (OS: Alpine 3.21.3) | `3` CRITICAL / `75` HIGH in base Alpine packages | Added `apk upgrade --no-cache` in `frontend/Dockerfile` | `0` CRITICAL / `0` HIGH / `0` secrets |

> Note: Trivy warned that `alpine 3.21.3` reached upstream EOL; migrating the runtime stage to a newer supported `nginxinc/nginx-unprivileged` Alpine tag is tracked for post-`v0.1.0` maintenance.

## 2. Container & Runtime Hardening
- **Non-root execution:** `backend` runs as UID/GID `10001` with `readOnlyRootFilesystem: true` and `capabilities.drop: ["ALL"]`; `frontend` runs as UID/GID `101` (`nginx-unprivileged`) with `automountServiceAccountToken: false`.
- **Credential isolation:** `.env`, `*.kubeconfig`, `*.pem`, `*.key`, and `*.crt` are excluded in `.gitignore` and `.dockerignore`; Kubernetes deployments reference external Secret `open-cloudops-secrets`.
- **Log & error sanitization:** `backend/app/security.py` masks Bearer tokens, passwords, secrets, and private key blocks in pod logs and audit entries; API errors return structured `{ error: { code, message, request_id } }` without stack traces.
- **LXD & Kubernetes boundaries:** LXD client trust uses `--restricted --projects default` over mutual TLS; Kubernetes RBAC is scoped to `cloudops-demo` and verified negatively against `default` and `kube-system`.
