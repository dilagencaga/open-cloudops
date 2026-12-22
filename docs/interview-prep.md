# Written Interview & Submission Reference

## Project Links
- **Repository:** https://github.com/dilagencaga/open-cloudops
- **Release (`v0.1.0`):** https://github.com/dilagencaga/open-cloudops/releases/tag/v0.1.0
- **Canonical LXD UI Contribution:** https://github.com/canonical/lxd-ui/pull/2534 *(Status: Merged into `canonical:main` — `8f8b5bc`)*
- **Architecture Decision Records:**
  - [ADR-001: LXD Inventory & WSL2 Runtime Fallback](adr/ADR-001-lxd-and-wsl2-runtime.md)
  - [ADR-002: Namespace Isolation & Scoped Kubernetes RBAC](adr/ADR-002-namespace-isolation-and-rbac.md)
  - [ADR-003: API Control Plane & GitOps Ownership](adr/ADR-003-api-control-and-gitops-ownership.md)
- **Verification & Security Reports:**
  - [Testing, Accessibility & k6 Benchmark Report](testing-and-benchmarks.md)
  - [Trivy Security Scan & Hardening Report](security-report.md)
  - [Engineering Case Study](technical-article.md)

## Quick Answers to Likely Review Questions
- **Why FastAPI + React/TypeScript?** Strict Pydantic request/response validation, typed OpenAPI schema, clean async separation from synchronous Kubernetes client calls, and a type-safe, accessible React UI that keeps credentials out of browser storage.
- **How are security boundaries enforced?** Browser never touches Kubernetes tokens or LXD certs; LXD client cert is `--restricted --projects default` over mutual TLS; Kubernetes ServiceAccount is bound by a namespaced `Role` solely to `cloudops-demo` (negatively verified via `kubectl auth can-i`); `DELETE` enforces `app.kubernetes.io/managed-by: open-cloudops`.
- **What trade-offs were made for the 12-day scope?** Terraform/Ansible/Argo CD and PostgreSQL audit persistence were kept out of `v0.1.0`; WSL2 LXD system containers were used instead of KVM nested VMs on a 16 GB Windows host (`ADR-001`).
- **What was discovered through real testing?**
  1. Enabling MicroK8s RBAC revealed missing `deployments/scale` permission in `rbac.yaml`, fixed and verified live.
  2. `@axe-core/playwright` caught `3.64:1` contrast on `#e95420` buttons, fixed to `#b8370c` (`4.5:1+`).
  3. Trivy image scans caught OS CVEs and `starlette 0.41.3` CVEs, fixed via base image upgrades and `fastapi==0.168.1` (`0` CRITICAL/HIGH remaining).
