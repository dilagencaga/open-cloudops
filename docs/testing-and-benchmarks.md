# Testing, Accessibility, and Performance Report

All checks below were executed against the local Open CloudOps environment (Windows 10 Pro host + WSL2 Ubuntu 24.04, MicroK8s `v1.35.6`, LXD `6.10.3`).

## 1. Backend Lint & Unit/Integration Tests
- **Ruff (`ruff check app ../tests/backend`):** Passed (`0` errors).
- **Pytest (`pytest -v`):** `6 passed` (`test_healthz_and_readyz`, `test_auth_required_and_rejected`, `test_list_instances_and_upstream_failure`, `test_deployment_lifecycle_and_validation`, `test_missing_resource_conflict_forbidden_and_timeout`, `test_env_allowed_images_csv_and_request_id_propagation`).

## 2. Frontend Checks, E2E, and Accessibility
- **Lint (`npm run lint`):** Passed (`0` errors).
- **Typecheck (`npm run typecheck`):** Passed (`0` errors).
- **Production Build (`npm run build`):** Passed (`dist/index.html`, CSS/JS bundle built).
- **Playwright + `@axe-core/playwright` (`npx playwright test`):** `2 passed` (`4.3s`), `0` `axe-core` violations across both unauthenticated and authenticated dashboard states.
  - Note: Initial `axe-core` scan caught a WCAG 2 AA color-contrast failure (`3.64:1` vs `4.5:1`) on `.btn-accent` (`#e95420` with `#ffffff`); fixed by updating `--accent` to `#b8370c` (`--accent-hover: #962c09`).
- **Manual Keyboard Navigation Check:** Verified skip-to-content link, visible `:focus-visible` outlines, Enter submission on the auth form, Tab traversal through tables/actions, and `Escape` dismissal of the destructive delete confirmation dialog.
- **Limitation:** Automated `axe-core` rules do not by themselves guarantee full WCAG 2.1 AA compliance across all assistive technologies and user journeys.

## 3. Kubernetes RBAC Negative Verification
Verified with MicroK8s RBAC enabled (`microk8s enable rbac`) for `system:serviceaccount:cloudops-demo:open-cloudops-controller`:
- `kubectl auth can-i list deployments -n cloudops-demo` → `yes`
- `kubectl auth can-i list deployments -n default` → `no`
- `kubectl auth can-i list pods -n kube-system` → `no`

## 4. k6 Load Benchmark (`GET /api/v1/deployments`)
- **Command:** `k6 run tests/performance/list-deployments.js`
- **Conditions:** Local WSL2 Ubuntu 24.04 Uvicorn single-worker FastAPI talking to local MicroK8s `v1.35.6` (`cloudops-demo` namespace containing 1 deployment). Load tiers: `1 VU` (10s), `5 VUs` (10s), `10 VUs` (10s) with `0.2s` think time.
- **Measured Results:**
  - Total HTTP requests: `727` (`20.72 req/s` aggregate across test window)
  - Failed requests (`http_req_failed`): `0.00%` (`0 / 727`)
  - Checks passed: `100.00%` (`1454 / 1454`)
  - Latency `min`: `10.23 ms`
  - Latency `med (p50)`: `18.95 ms`
  - Latency `avg`: `21.65 ms`
  - Latency `p(90)`: `30.33 ms`
  - Latency `p(95)`: `49.82 ms` (threshold `< 500 ms` passed)
  - Latency `max`: `77.26 ms`
