import type {
  ApiErrorPayload,
  CreateDeploymentRequest,
  DeploymentActionResponse,
  DeploymentListResponse,
  DeploymentLogsResponse,
  HealthResponse,
  InstanceListResponse,
  ReadinessResponse,
} from "./types";

export class CloudOpsApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId: string;

  constructor(status: number, code: string, message: string, requestId: string) {
    super(message);
    this.name = "CloudOpsApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(path, {
    ...options,
    headers,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const text = await response.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    const errPayload = parsed as ApiErrorPayload | null;
    const code = errPayload?.error?.code ?? "HTTP_ERROR";
    const message =
      errPayload?.error?.message ??
      `Request failed with status ${response.status}`;
    const requestId =
      errPayload?.error?.request_id ??
      response.headers.get("X-Request-ID") ??
      "unknown";
    throw new CloudOpsApiError(response.status, code, message, requestId);
  }

  return parsed as T;
}

export const apiClient = {
  getHealth: () => requestJson<HealthResponse>("/healthz"),

  getReadiness: async (): Promise<ReadinessResponse> => {
    const response = await fetch("/readyz");
    const data = (await response.json()) as ReadinessResponse;
    return data;
  },

  listInstances: (token: string) =>
    requestJson<InstanceListResponse>("/api/v1/instances", {}, token),

  listDeployments: (token: string) =>
    requestJson<DeploymentListResponse>("/api/v1/deployments", {}, token),

  createDeployment: (token: string, payload: CreateDeploymentRequest) =>
    requestJson<DeploymentActionResponse>(
      "/api/v1/deployments",
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
      token,
    ),

  scaleDeployment: (token: string, name: string, replicas: number) =>
    requestJson<DeploymentActionResponse>(
      `/api/v1/deployments/${encodeURIComponent(name)}/scale`,
      {
        method: "PATCH",
        body: JSON.stringify({ replicas }),
      },
      token,
    ),

  getDeploymentLogs: (
    token: string,
    name: string,
    pod?: string,
    tailLines = 100,
  ) => {
    const params = new URLSearchParams({ tail_lines: String(tailLines) });
    if (pod) params.set("pod", pod);
    return requestJson<DeploymentLogsResponse>(
      `/api/v1/deployments/${encodeURIComponent(name)}/logs?${params.toString()}`,
      {},
      token,
    );
  },

  rollbackDeployment: (token: string, name: string) =>
    requestJson<DeploymentActionResponse>(
      `/api/v1/deployments/${encodeURIComponent(name)}/rollback`,
      { method: "POST" },
      token,
    ),

  deleteDeployment: (token: string, name: string) =>
    requestJson<void>(
      `/api/v1/deployments/${encodeURIComponent(name)}`,
      { method: "DELETE" },
      token,
    ),
};
