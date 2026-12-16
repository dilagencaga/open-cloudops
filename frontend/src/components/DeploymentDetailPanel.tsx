import { useCallback, useEffect, useState } from "react";
import { apiClient, CloudOpsApiError } from "../api/client";
import type { DeploymentLogsResponse, DeploymentSummary } from "../api/types";

interface DeploymentDetailPanelProps {
  token: string;
  deployment: DeploymentSummary;
  onClose: () => void;
  onScale: (name: string, replicas: number) => Promise<void>;
  onRollback: (name: string) => Promise<void>;
  onRequestDelete: (name: string) => void;
  actionBusy: boolean;
}

export function DeploymentDetailPanel({
  token,
  deployment,
  onClose,
  onScale,
  onRollback,
  onRequestDelete,
  actionBusy,
}: DeploymentDetailPanelProps) {
  const [scaleReplicas, setScaleReplicas] = useState<number>(
    deployment.desired_replicas,
  );
  const [selectedPod, setSelectedPod] = useState<string>("");
  const [tailLines, setTailLines] = useState<number>(100);
  const [logsState, setLogsState] = useState<{
    loading: boolean;
    error: string | null;
    data: DeploymentLogsResponse | null;
  }>({ loading: false, error: null, data: null });

  useEffect(() => {
    setScaleReplicas(deployment.desired_replicas);
  }, [deployment.name, deployment.desired_replicas]);

  const fetchLogs = useCallback(
    async (podOverride?: string) => {
      setLogsState((prev) => ({ ...prev, loading: true, error: null }));
      try {
        const res = await apiClient.getDeploymentLogs(
          token,
          deployment.name,
          podOverride || undefined,
          tailLines,
        );
        setSelectedPod(res.pod);
        setLogsState({ loading: false, error: null, data: res });
      } catch (err) {
        const msg =
          err instanceof CloudOpsApiError
            ? `${err.code}: ${err.message} (request_id: ${err.requestId})`
            : "Failed to load deployment logs.";
        setLogsState({ loading: false, error: msg, data: null });
      }
    },
    [token, deployment.name, tailLines],
  );

  useEffect(() => {
    void fetchLogs();
  }, [fetchLogs]);

  return (
    <section
      className="card"
      aria-labelledby="detail-panel-title"
      data-testid="deployment-detail"
    >
      <div className="card-header">
        <div>
          <h2 id="detail-panel-title" className="card-title">
            Workload Details: <span className="mono">{deployment.name}</span>
          </h2>
          <p className="field-hint">
            Namespace: <span className="mono">{deployment.namespace}</span> · Image:{" "}
            <span className="mono">{deployment.image}</span> · Revision:{" "}
            {deployment.revision ?? "—"}
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={onClose}
        >
          Close Details
        </button>
      </div>

      <div className="form-grid" style={{ marginBottom: "1rem" }}>
        <div className="field">
          <label htmlFor="detail-scale-replicas">Scale Replicas (0–5)</label>
          <input
            id="detail-scale-replicas"
            type="number"
            min={0}
            max={5}
            value={scaleReplicas}
            onChange={(e) => setScaleReplicas(Number(e.target.value))}
          />
        </div>
        <div className="actions-row">
          <button
            type="button"
            className="btn btn-primary"
            disabled={actionBusy}
            onClick={() => void onScale(deployment.name, scaleReplicas)}
          >
            Apply Scale
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            disabled={actionBusy}
            onClick={() => void onRollback(deployment.name)}
          >
            Rollback Revision
          </button>
          <button
            type="button"
            className="btn btn-danger"
            disabled={actionBusy || !deployment.managed_by_platform}
            onClick={() => onRequestDelete(deployment.name)}
          >
            Delete Workload
          </button>
        </div>
      </div>

      <div className="card-header" style={{ marginTop: "1rem" }}>
        <h3 className="card-title" style={{ fontSize: "1rem" }}>
          Pod Logs (Masked)
        </h3>
        <div className="actions-row">
          {logsState.data && logsState.data.available_pods.length > 0 && (
            <div className="field" style={{ minWidth: "220px" }}>
              <label htmlFor="log-pod-select" className="skip-link">
                Select Pod
              </label>
              <select
                id="log-pod-select"
                aria-label="Select pod for logs"
                value={selectedPod}
                onChange={(e) => {
                  setSelectedPod(e.target.value);
                  void fetchLogs(e.target.value);
                }}
              >
                {logsState.data.available_pods.map((pod) => (
                  <option key={pod} value={pod}>
                    {pod}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div className="field" style={{ width: "110px" }}>
            <label htmlFor="log-tail-lines" className="skip-link">
              Tail lines
            </label>
            <select
              id="log-tail-lines"
              aria-label="Tail lines"
              value={tailLines}
              onChange={(e) => setTailLines(Number(e.target.value))}
            >
              <option value={50}>50 lines</option>
              <option value={100}>100 lines</option>
              <option value={250}>250 lines</option>
            </select>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            disabled={logsState.loading}
            onClick={() => void fetchLogs(selectedPod)}
          >
            {logsState.loading ? "Refreshing..." : "Refresh Logs"}
          </button>
        </div>
      </div>

      {logsState.loading && !logsState.data && (
        <p role="status">Loading pod logs...</p>
      )}
      {logsState.error && (
        <div className="alert alert-error" role="alert">
          {logsState.error}
        </div>
      )}
      {logsState.data && (
        <pre className="log-viewer" tabIndex={0} aria-label="Pod log output">
          {logsState.data.logs || "(No log lines emitted yet.)"}
        </pre>
      )}
    </section>
  );
}
