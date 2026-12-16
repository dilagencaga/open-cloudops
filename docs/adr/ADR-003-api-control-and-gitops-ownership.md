# ADR-003: API Control Plane & GitOps Ownership Boundaries

- **Status:** Accepted
- **Date:** 2026-12-16

## Context
Open CloudOps allows operators to deploy, scale, roll back, and delete demo workloads dynamically via a REST API (`FastAPI /api/v1`). At the same time, the platform itself is packaged as a Helm chart and may optionally be synchronized from Git by Argo CD. If both GitOps reconciliation and the REST API attempted to manage the same Kubernetes resources, configuration drift and reconciliation loops would occur.

## Decision
1. Separate ownership cleanly by namespace and resource responsibility:
   - **Platform Control Plane (`cloudops-system`):** Managed declaratively via Helm (`helm/open-cloudops`) and optionally GitOps (Argo CD).
   - **Demo Workloads (`cloudops-demo`):** Managed imperatively by the Open CloudOps FastAPI backend via scoped Kubernetes API calls.
2. Tag all workloads created through the API with `app.kubernetes.io/managed-by: open-cloudops`.
3. Enforce this boundary in `DELETE /api/v1/deployments/{name}`, rejecting deletion requests (`403 Forbidden`) for workloads not labeled as platform-managed.
4. Keep GitOps (Argo CD) optional for v0.1.0 and never point it at `cloudops-demo` workloads managed by the API.

## Alternatives Considered
- **Have FastAPI commit YAML manifests back to Git on every UI deploy/scale:** Rejected as overly complex for v0.1.0 and introducing commit latency and merge-conflict risks into interactive operations.
- **Let Argo CD manage `cloudops-demo` alongside FastAPI:** Rejected because Argo CD auto-sync would revert interactive scale and deploy actions triggered from the web UI.

## Consequences
- Positive: Zero reconciliation fights between Helm/Argo CD and interactive API operations.
- Positive: Clear, auditable ownership via `app.kubernetes.io/managed-by` labels.
- Negative: State changes made in `cloudops-demo` through the UI are ephemeral to the cluster rather than stored in Git.
