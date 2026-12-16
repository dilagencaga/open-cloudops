export interface HealthResponse {
  status: string;
  service: string;
  version: string;
}

export interface ReadinessResponse {
  status: string;
  kubernetes: string;
  lxd: string;
}

export interface InstanceSummary {
  name: string;
  status: string;
  type: string;
  architecture: string | null;
  cpu_limit: string | null;
  memory_limit: string | null;
  ipv4: string[];
  created_at: string | null;
}

export interface InstanceListResponse {
  items: InstanceSummary[];
  project: string;
  total: number;
}

export interface DeploymentSummary {
  name: string;
  namespace: string;
  image: string;
  desired_replicas: number;
  ready_replicas: number;
  available_replicas: number;
  status: string;
  managed_by_platform: boolean;
  revision: number | null;
  created_at: string | null;
}

export interface DeploymentListResponse {
  items: DeploymentSummary[];
  namespace: string;
  total: number;
}

export interface CreateDeploymentRequest {
  name: string;
  image: string;
  replicas: number;
}

export interface DeploymentActionResponse {
  operation_id: string;
  action: string;
  deployment: DeploymentSummary;
}

export interface DeploymentLogsResponse {
  deployment: string;
  pod: string;
  available_pods: string[];
  tail_lines: number;
  logs: string;
}

export interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
    request_id: string;
  };
}
