# ADR-002: Namespace Isolation & Scoped Kubernetes RBAC

- **Status:** Accepted
- **Date:** 2026-12-16

## Context
Open CloudOps provides a web UI and FastAPI backend capable of deploying, scaling, inspecting logs, rolling back, and deleting Kubernetes workloads. Allowing cluster-admin credentials in the web control plane would create an unacceptable blast radius.

## Decision
1. Isolate all demo workloads managed by the API inside a dedicated namespace: `cloudops-demo`.
2. Authenticate the FastAPI Kubernetes adapter using a dedicated ServiceAccount (`open-cloudops-controller` in `cloudops-demo`) bound exclusively via a namespaced `Role` and `RoleBinding` (`open-cloudops-workload-manager`).
3. Grant permissions only for `deployments`, `replicasets`, `pods`, `pods/log`, `services`, and `events` within `cloudops-demo`.
4. Never expose Kubernetes tokens or kubeconfig files to the React browser client; all requests pass through FastAPI validation and allowlists.
5. Restrict `DELETE /api/v1/deployments/{name}` in the API layer to workloads carrying `app.kubernetes.io/managed-by: open-cloudops`.

## Alternatives Considered
- **Cluster-wide `ClusterRole` with backend-only namespace filtering:** Rejected because defense-in-depth requires Kubernetes API-level enforcement even if an application bug occurs.
- **Per-user OIDC Kubernetes impersonation:** Deferred beyond v0.1.0 MVP to keep initial setup self-contained on MicroK8s.

## Consequences
- Positive: Cross-namespace reads or mutations (e.g., `kube-system` or `default`) are rejected by the Kubernetes API server itself (`403 Forbidden`).
- Positive: Negatively testable via `kubectl auth can-i`.
- Negative: Multi-namespace workload management in future releases will require explicit additional `RoleBinding` grants per target namespace.
