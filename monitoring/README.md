# Observability & Monitoring

The FastAPI backend exposes Prometheus metrics at `GET /metrics`:
- `cloudops_http_requests_total{method, path, status}`
- `cloudops_http_request_duration_seconds_bucket{method, path, le}`

## Files
- `prometheus.yml`: Scrape configuration targeting `open-cloudops-backend:8000/metrics`.
- `grafana-dashboard.json`: Importable Grafana dashboard tracking request rate, 4xx/5xx error rate, and p50/p95 latency.

## Kubernetes Resource Metrics (MicroK8s)
To collect node/pod CPU and memory metrics in MicroK8s:
```bash
sudo microk8s enable metrics-server
microk8s kubectl top nodes
microk8s kubectl top pods -n cloudops-demo
```
