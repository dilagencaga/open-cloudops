import { FormEvent, useCallback, useEffect, useState } from "react";
import { apiClient, CloudOpsApiError } from "./api/client";
import type {
  DeploymentSummary,
  HealthResponse,
  InstanceSummary,
  ReadinessResponse,
} from "./api/types";
import { ConfirmModal } from "./components/ConfirmModal";
import { DeploymentDetailPanel } from "./components/DeploymentDetailPanel";

const ALLOWED_IMAGES = [
  "nginx:1.27.3-alpine",
  "nginx:1.27-alpine",
  "hashicorp/http-echo:1.0.0",
];

function statusBadgeClass(statusText: string): string {
  const lower = statusText.toLowerCase();
  if (lower === "ok" || lower === "ready" || lower === "healthy" || lower === "running") {
    return "badge badge-ok";
  }
  if (lower === "progressing" || lower === "degraded" || lower === "scaledtozero") {
    return "badge badge-warn";
  }
  return "badge badge-danger";
}

function statusPrefix(statusText: string): string {
  const lower = statusText.toLowerCase();
  if (lower === "ok" || lower === "ready" || lower === "healthy" || lower === "running") {
    return "OK:";
  }
  if (lower === "progressing" || lower === "degraded" || lower === "scaledtozero") {
    return "WARN:";
  }
  return "ERR:";
}

export function App() {
  // Token stays strictly in React memory (never persisted to localStorage or repo).
  const [tokenInput, setTokenInput] = useState("");
  const [activeToken, setActiveToken] = useState("");

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [clusterError, setClusterError] = useState<string | null>(null);

  const [instances, setInstances] = useState<InstanceSummary[]>([]);
  const [instancesLoading, setInstancesLoading] = useState(false);
  const [instancesError, setInstancesError] = useState<string | null>(null);

  const [deployments, setDeployments] = useState<DeploymentSummary[]>([]);
  const [deploymentsNamespace, setDeploymentsNamespace] = useState("cloudops-demo");
  const [deploymentsLoading, setDeploymentsLoading] = useState(false);
  const [deploymentsError, setDeploymentsError] = useState<string | null>(null);

  const [selectedName, setSelectedName] = useState<string | null>(null);

  const [deployName, setDeployName] = useState("");
  const [deployImage, setDeployImage] = useState(ALLOWED_IMAGES[0]);
  const [deployReplicas, setDeployReplicas] = useState(1);

  const [actionBusy, setActionBusy] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: "success" | "error";
    text: string;
  } | null>(null);

  const [deleteTarget, setDeleteTarget] = useState<string | null>(null);

  const loadClusterStatus = useCallback(async () => {
    setClusterError(null);
    try {
      const [h, r] = await Promise.all([
        apiClient.getHealth(),
        apiClient.getReadiness(),
      ]);
      setHealth(h);
      setReadiness(r);
    } catch (err) {
      setClusterError(
        err instanceof Error ? err.message : "Unable to check cluster status.",
      );
    }
  }, []);

  const loadControlPlaneData = useCallback(async (token: string) => {
    if (!token) return;
    setInstancesLoading(true);
    setInstancesError(null);
    setDeploymentsLoading(true);
    setDeploymentsError(null);

    const [instRes, depRes] = await Promise.allSettled([
      apiClient.listInstances(token),
      apiClient.listDeployments(token),
    ]);

    if (instRes.status === "fulfilled") {
      setInstances(instRes.value.items);
    } else {
      const err = instRes.reason;
      setInstancesError(
        err instanceof CloudOpsApiError
          ? `${err.code}: ${err.message} (request_id: ${err.requestId})`
          : "Failed to load LXD instances.",
      );
    }
    setInstancesLoading(false);

    if (depRes.status === "fulfilled") {
      setDeployments(depRes.value.items);
      setDeploymentsNamespace(depRes.value.namespace);
    } else {
      const err = depRes.reason;
      setDeploymentsError(
        err instanceof CloudOpsApiError
          ? `${err.code}: ${err.message} (request_id: ${err.requestId})`
          : "Failed to load Kubernetes deployments.",
      );
    }
    setDeploymentsLoading(false);
  }, []);

  useEffect(() => {
    void loadClusterStatus();
  }, [loadClusterStatus]);

  useEffect(() => {
    if (activeToken) {
      void loadControlPlaneData(activeToken);
    }
  }, [activeToken, loadControlPlaneData]);

  const handleAuthSubmit = (e: FormEvent) => {
    e.preventDefault();
    const trimmed = tokenInput.trim();
    if (!trimmed) {
      setFeedback({ kind: "error", text: "Please enter an operator Bearer token." });
      return;
    }
    setFeedback(null);
    setActiveToken(trimmed);
  };

  const handleSignOut = () => {
    setActiveToken("");
    setTokenInput("");
    setInstances([]);
    setDeployments([]);
    setSelectedName(null);
    setInstancesError(null);
    setDeploymentsError(null);
    setFeedback({ kind: "success", text: "Operator session cleared from memory." });
  };

  const handleDeploy = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeToken) return;
    setActionBusy(true);
    setFeedback(null);
    try {
      const res = await apiClient.createDeployment(activeToken, {
        name: deployName.trim(),
        image: deployImage,
        replicas: deployReplicas,
      });
      setFeedback({
        kind: "success",
        text: `Created deployment '${res.deployment.name}' (operation ${res.operation_id}).`,
      });
      setDeployName("");
      setDeployReplicas(1);
      setSelectedName(res.deployment.name);
      await loadControlPlaneData(activeToken);
    } catch (err) {
      const msg =
        err instanceof CloudOpsApiError
          ? `${err.code}: ${err.message} (request_id: ${err.requestId})`
          : "Deployment creation failed.";
      setFeedback({ kind: "error", text: msg });
    } finally {
      setActionBusy(false);
    }
  };

  const handleScale = async (name: string, replicas: number) => {
    if (!activeToken) return;
    setActionBusy(true);
    setFeedback(null);
    try {
      const res = await apiClient.scaleDeployment(activeToken, name, replicas);
      setFeedback({
        kind: "success",
        text: `Scaled '${res.deployment.name}' to ${res.deployment.desired_replicas} replicas (operation ${res.operation_id}).`,
      });
      await loadControlPlaneData(activeToken);
    } catch (err) {
      const msg =
        err instanceof CloudOpsApiError
          ? `${err.code}: ${err.message} (request_id: ${err.requestId})`
          : "Scale failed.";
      setFeedback({ kind: "error", text: msg });
    } finally {
      setActionBusy(false);
    }
  };

  const handleRollback = async (name: string) => {
    if (!activeToken) return;
    setActionBusy(true);
    setFeedback(null);
    try {
      const res = await apiClient.rollbackDeployment(activeToken, name);
      setFeedback({
        kind: "success",
        text: `Rolled back '${res.deployment.name}' (operation ${res.operation_id}).`,
      });
      await loadControlPlaneData(activeToken);
    } catch (err) {
      const msg =
        err instanceof CloudOpsApiError
          ? `${err.code}: ${err.message} (request_id: ${err.requestId})`
          : "Rollback failed.";
      setFeedback({ kind: "error", text: msg });
    } finally {
      setActionBusy(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!activeToken || !deleteTarget) return;
    setActionBusy(true);
    setFeedback(null);
    try {
      await apiClient.deleteDeployment(activeToken, deleteTarget);
      setFeedback({
        kind: "success",
        text: `Deleted platform-managed workload '${deleteTarget}'.`,
      });
      if (selectedName === deleteTarget) {
        setSelectedName(null);
      }
      setDeleteTarget(null);
      await loadControlPlaneData(activeToken);
    } catch (err) {
      const msg =
        err instanceof CloudOpsApiError
          ? `${err.code}: ${err.message} (request_id: ${err.requestId})`
          : "Delete failed.";
      setFeedback({ kind: "error", text: msg });
    } finally {
      setActionBusy(false);
    }
  };

  const selectedDeployment =
    deployments.find((d) => d.name === selectedName) ?? null;

  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>

      <header className="app-header">
        <div className="header-inner">
          <div>
            <h1 className="brand-title">Open CloudOps</h1>
            <p className="brand-subtitle">
              LXD Inventory &amp; Scoped MicroK8s Control Plane
            </p>
          </div>
          <div className="actions-row">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                void loadClusterStatus();
                if (activeToken) void loadControlPlaneData(activeToken);
              }}
            >
              Refresh Status
            </button>
            {activeToken && (
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={handleSignOut}
              >
                Clear Token
              </button>
            )}
          </div>
        </div>
      </header>

      <main id="main-content" className="container">
        {feedback && (
          <div
            className={`alert ${
              feedback.kind === "success" ? "alert-success" : "alert-error"
            }`}
            role={feedback.kind === "error" ? "alert" : "status"}
            aria-live="polite"
          >
            {feedback.text}
          </div>
        )}

        <section className="card" aria-labelledby="cluster-status-heading">
          <div className="card-header">
            <h2 id="cluster-status-heading" className="card-title">
              Platform Health &amp; Connectivity
            </h2>
            {health && <span className="mono">API v{health.version}</span>}
          </div>

          {clusterError && (
            <div className="alert alert-error" role="alert">
              {clusterError}
            </div>
          )}

          {!health && !clusterError && (
            <p role="status">Checking API health...</p>
          )}

          {readiness && (
            <div className="status-grid">
              <div className="status-tile">
                <div className="status-label">Control Plane</div>
                <div className="status-value">
                  <span className={statusBadgeClass(readiness.status)}>
                    {statusPrefix(readiness.status)} {readiness.status}
                  </span>
                </div>
              </div>
              <div className="status-tile">
                <div className="status-label">MicroK8s API</div>
                <div className="status-value">
                  <span className={statusBadgeClass(readiness.kubernetes)}>
                    {statusPrefix(readiness.kubernetes)} {readiness.kubernetes}
                  </span>
                </div>
              </div>
              <div className="status-tile">
                <div className="status-label">LXD TLS API</div>
                <div className="status-value">
                  <span className={statusBadgeClass(readiness.lxd)}>
                    {statusPrefix(readiness.lxd)} {readiness.lxd}
                  </span>
                </div>
              </div>
            </div>
          )}
        </section>

        {!activeToken ? (
          <section className="card" aria-labelledby="auth-heading">
            <h2 id="auth-heading" className="card-title">
              Operator Authentication
            </h2>
            <p className="field-hint">
              Enter your server-validated Bearer token. Credentials stay strictly in
              in-memory session state and are never written to browser storage.
            </p>
            <form className="form-grid" onSubmit={handleAuthSubmit}>
              <div className="field">
                <label htmlFor="operator-token">Bearer Token</label>
                <input
                  id="operator-token"
                  type="password"
                  autoComplete="off"
                  required
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  placeholder="Enter operator API token"
                />
              </div>
              <div>
                <button type="submit" className="btn btn-primary">
                  Connect Control Plane
                </button>
              </div>
            </form>
          </section>
        ) : (
          <>
            <section className="card" aria-labelledby="deploy-heading">
              <div className="card-header">
                <h2 id="deploy-heading" className="card-title">
                  Deploy Workload to{" "}
                  <span className="mono">{deploymentsNamespace}</span>
                </h2>
              </div>
              <form className="form-grid" onSubmit={(e) => void handleDeploy(e)}>
                <div className="field">
                  <label htmlFor="deploy-name">Workload Name</label>
                  <input
                    id="deploy-name"
                    type="text"
                    required
                    pattern="^[a-z0-9]([-a-z0-9]{0,61}[a-z0-9])?$"
                    value={deployName}
                    onChange={(e) => setDeployName(e.target.value)}
                    placeholder="e.g. demo-web"
                  />
                  <span className="field-hint">
                    Lowercase alphanumeric and hyphens only (DNS-1123).
                  </span>
                </div>

                <div className="field">
                  <label htmlFor="deploy-image">Allowlisted Image</label>
                  <select
                    id="deploy-image"
                    value={deployImage}
                    onChange={(e) => setDeployImage(e.target.value)}
                  >
                    {ALLOWED_IMAGES.map((img) => (
                      <option key={img} value={img}>
                        {img}
                      </option>
                    ))}
                  </select>
                  <span className="field-hint">
                    Restricted to platform-approved OCI images.
                  </span>
                </div>

                <div className="field">
                  <label htmlFor="deploy-replicas">Initial Replicas</label>
                  <input
                    id="deploy-replicas"
                    type="number"
                    min={1}
                    max={5}
                    required
                    value={deployReplicas}
                    onChange={(e) => setDeployReplicas(Number(e.target.value))}
                  />
                  <span className="field-hint">Allowed range: 1 to 5.</span>
                </div>

                <div>
                  <button
                    type="submit"
                    className="btn btn-accent"
                    disabled={actionBusy}
                  >
                    {actionBusy ? "Deploying..." : "Deploy Workload"}
                  </button>
                </div>
              </form>
            </section>

            <section className="card" aria-labelledby="lxd-heading">
              <div className="card-header">
                <h2 id="lxd-heading" className="card-title">
                  LXD Instance Inventory (Read-Only)
                </h2>
                <span className="field-hint">{instances.length} instance(s)</span>
              </div>

              {instancesLoading && <p role="status">Loading LXD inventory...</p>}
              {instancesError && (
                <div className="alert alert-error" role="alert">
                  {instancesError}
                </div>
              )}
              {!instancesLoading && !instancesError && instances.length === 0 && (
                <div className="alert alert-info">
                  No LXD instances found in the configured project.
                </div>
              )}
              {!instancesLoading && instances.length > 0 && (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Name</th>
                        <th scope="col">Type</th>
                        <th scope="col">Status</th>
                        <th scope="col">CPU / Memory</th>
                        <th scope="col">IPv4</th>
                      </tr>
                    </thead>
                    <tbody>
                      {instances.map((inst) => (
                        <tr key={inst.name}>
                          <td className="mono">{inst.name}</td>
                          <td>{inst.type}</td>
                          <td>
                            <span className={statusBadgeClass(inst.status)}>
                              {statusPrefix(inst.status)} {inst.status}
                            </span>
                          </td>
                          <td>
                            {inst.cpu_limit ?? "default"} CPU /{" "}
                            {inst.memory_limit ?? "default"}
                          </td>
                          <td className="mono">
                            {inst.ipv4.length > 0 ? inst.ipv4.join(", ") : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="card" aria-labelledby="k8s-heading">
              <div className="card-header">
                <h2 id="k8s-heading" className="card-title">
                  Kubernetes Workloads ({deploymentsNamespace})
                </h2>
                <span className="field-hint">
                  {deployments.length} deployment(s)
                </span>
              </div>

              {deploymentsLoading && (
                <p role="status">Loading Kubernetes deployments...</p>
              )}
              {deploymentsError && (
                <div className="alert alert-error" role="alert">
                  {deploymentsError}
                </div>
              )}
              {!deploymentsLoading &&
                !deploymentsError &&
                deployments.length === 0 && (
                  <div className="alert alert-info">
                    No deployments in <span className="mono">{deploymentsNamespace}</span>.
                    Use the form above to deploy your first workload.
                  </div>
                )}
              {!deploymentsLoading && deployments.length > 0 && (
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th scope="col">Name</th>
                        <th scope="col">Image</th>
                        <th scope="col">Replicas</th>
                        <th scope="col">Status</th>
                        <th scope="col">Managed</th>
                        <th scope="col">Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {deployments.map((dep) => (
                        <tr key={dep.name}>
                          <td className="mono">{dep.name}</td>
                          <td className="mono">{dep.image}</td>
                          <td>
                            {dep.ready_replicas}/{dep.desired_replicas} ready
                          </td>
                          <td>
                            <span className={statusBadgeClass(dep.status)}>
                              {statusPrefix(dep.status)} {dep.status}
                            </span>
                          </td>
                          <td>{dep.managed_by_platform ? "Platform" : "External"}</td>
                          <td>
                            <div className="actions-row">
                              <button
                                type="button"
                                className="btn btn-primary btn-sm"
                                onClick={() => setSelectedName(dep.name)}
                              >
                                Inspect &amp; Logs
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                disabled={actionBusy || dep.desired_replicas >= 5}
                                onClick={() =>
                                  void handleScale(
                                    dep.name,
                                    Math.min(5, dep.desired_replicas + 1),
                                  )
                                }
                              >
                                Scale +1
                              </button>
                              <button
                                type="button"
                                className="btn btn-secondary btn-sm"
                                disabled={actionBusy}
                                onClick={() => void handleRollback(dep.name)}
                              >
                                Rollback
                              </button>
                              <button
                                type="button"
                                className="btn btn-danger btn-sm"
                                disabled={actionBusy || !dep.managed_by_platform}
                                onClick={() => setDeleteTarget(dep.name)}
                              >
                                Delete
                              </button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            {selectedDeployment && (
              <DeploymentDetailPanel
                token={activeToken}
                deployment={selectedDeployment}
                onClose={() => setSelectedName(null)}
                onScale={handleScale}
                onRollback={handleRollback}
                onRequestDelete={(name) => setDeleteTarget(name)}
                actionBusy={actionBusy}
              />
            )}
          </>
        )}
      </main>

      <ConfirmModal
        open={deleteTarget !== null}
        title="Confirm Workload Deletion"
        description={`This will permanently delete deployment '${deleteTarget ?? ""}' and its Service from namespace '${deploymentsNamespace}'.`}
        confirmLabel="Delete Workload"
        busy={actionBusy}
        onConfirm={() => void handleConfirmDelete()}
        onCancel={() => setDeleteTarget(null)}
      />
    </>
  );
}

export default App;
