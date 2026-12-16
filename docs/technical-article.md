# Engineering Case Study: Designing a Scoped Control Plane for LXD and MicroK8s

When building **Open CloudOps**, the goal was not to wrap `kubectl` in a web form—it was to build a verifiable, least-privilege control plane that separates browser UI concerns from infrastructure credentials while remaining reproducible on a single developer workstation.

## 1. Architectural Boundary: Never Trust the Browser
In many internal dashboards, convenience wins over isolation: kubeconfig secrets or TLS client keys end up in frontend config or `localStorage`. In Open CloudOps:
- The React + TypeScript frontend communicates exclusively with FastAPI over the same origin (`/api/v1/*`, proxied by Vite in development and `nginx-unprivileged` in production).
- The operator Bearer token lives strictly in React memory state (`useState`), never in `localStorage` or bundled `VITE_*` variables.
- FastAPI holds the mutual-TLS client certificate for LXD (`--restricted --projects default`, read-only inventory) and a scoped Kubernetes `ServiceAccount` (`open-cloudops-controller`).

### Defense-in-Depth with Namespaced RBAC ([ADR-002](adr/ADR-002-namespace-isolation-and-rbac.md))
Rather than relying solely on FastAPI Python validation to restrict actions to `cloudops-demo`, Kubernetes itself enforces the boundary through a namespaced `Role` and `RoleBinding`. During live integration testing on MicroK8s `v1.35.6`:
- Enabling `microk8s enable rbac` immediately exposed a real permission gap: `deployments/scale` is a separate Kubernetes subresource from `deployments`, causing `PATCH /api/v1/deployments/{name}/scale` to fail with `403 Forbidden` until `deployments/scale` was explicitly added to `rbac.yaml`.
- Negative verification via `kubectl auth can-i` confirmed `yes` in `cloudops-demo` and `no` in both `default` and `kube-system`.

## 2. Adapting Infrastructure Constraints Honestly ([ADR-001](adr/ADR-001-lxd-and-wsl2-runtime.md))
The target hardware plan assumed a native Ubuntu host with KVM hardware virtualization (`lxc launch ... --vm`). On the Windows 10 Pro development workstation (16 GB RAM, WSL2 Ubuntu 24.04), `/dev/kvm` is unavailable inside WSL2. Instead of mocking LXD or forcing a heavy nested VM that would starve MicroK8s, Open CloudOps runs MicroK8s directly on Ubuntu 24.04 alongside LXD `6.10.3` system containers (`cloudops-node-01`). Because FastAPI reads LXD's `/1.0/instances` API uniformly, moving to a bare-metal KVM host requires zero application code changes.

## 3. Measured Quality, Accessibility, and Performance

### Automated Accessibility (`axe-core`) vs. Real Fixes
Running `@axe-core/playwright` against the live dashboard caught a genuine WCAG 2 AA contrast defect on the primary deploy button (Ubuntu orange `#e95420` with `#ffffff` text measured `3.64:1` vs `4.5:1`). Darkening the button palette to `#b8370c` resolved the violation across both unauthenticated and authenticated states (`2/2` Playwright tests passing, `0` `axe-core` violations), complemented by manual keyboard navigation (`Tab`, `Enter`, `Escape` modal dismissal).

### Security Scanning Remediation (`Trivy 0.77.0`)
Initial Trivy image scans surfaced `11` HIGH findings in Debian OS packages and `3` HIGH findings in `starlette 0.41.3` on the backend image, plus `3` CRITICAL / `75` HIGH OS findings on the unpatched Alpine frontend image. Upgrading base OS packages during Docker builds (`apt-get upgrade -y` / `apk upgrade --no-cache`) and updating `fastapi` to `0.168.1` (`starlette 1.10.0`) reduced all Trivy CRITICAL and HIGH findings to **0** across both images and dependency lockfiles.

### Load Benchmark (`k6`)
Running `k6 run tests/performance/list-deployments.js` against the live single-worker FastAPI + MicroK8s stack across 1, 5, and 10 virtual users (`727` total requests over `35.1s`) produced:
- **Error rate:** `0.00%` (`0 / 727`)
- **Median latency (`p50`):** `18.95 ms`
- **95th percentile (`p95`):** `49.82 ms` (max `77.26 ms`)
- **Throughput:** `20.72 req/s`

These measurements show that a thin, async-wrapped Kubernetes client (`asyncio.to_thread` with explicit timeouts) handles concurrent dashboard polling comfortably within single-node resource budgets while preserving strict security boundaries.
