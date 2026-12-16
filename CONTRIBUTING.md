# Contributing to Open CloudOps

Thank you for contributing to Open CloudOps!

## Workflow
1. Create a focused feature branch from `main` (e.g., `feat/api-healthz`, `fix/rbac-role`, `docs/adr-001`).
2. Keep commits small, descriptive, and scoped to a single change.
3. Never commit secrets, certificates, `.env` files, or kubeconfigs.
4. Ensure all relevant checks pass before opening a pull request:
   - Backend: `pytest -q`
   - Frontend: lint, typecheck, and `npm run build`
   - Helm: `helm lint helm/open-cloudops`
   - Security / A11y: Trivy, Gitleaks, Playwright + `axe-core`

## Architecture Decisions
Significant architectural choices must be documented under `docs/adr/` with Context, Decision, Alternatives, and Consequences.
