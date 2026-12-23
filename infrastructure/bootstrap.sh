#!/usr/bin/env bash
set -euo pipefail

# Idempotent single-command bootstrap for Open CloudOps on Ubuntu 24.04 (native or WSL2).
# Keeps LXD bound to 127.0.0.1, generates per-host TLS certs + random token, and applies scoped RBAC.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CONF_DIR="${CLOUDOPS_CONFIG_DIR:-$HOME/.config/open-cloudops}"

if ! command -v microk8s >/dev/null 2>&1 || ! command -v lxc >/dev/null 2>&1 || ! command -v docker >/dev/null 2>&1; then
  bash "$SCRIPT_DIR/setup-ubuntu.sh"
fi

echo "[1/5] Waiting for MicroK8s readiness..."
sudo microk8s status --wait-ready >/dev/null

echo "[2/5] Applying scoped cloudops-demo namespace, RBAC, and demo workload..."
microk8s kubectl apply -f "$REPO_ROOT/kubernetes/demo/namespace.yaml"
microk8s kubectl apply -f "$REPO_ROOT/kubernetes/demo/rbac.yaml"
microk8s kubectl apply -f "$REPO_ROOT/kubernetes/demo/demo-deployment.yaml"
microk8s kubectl apply -f "$REPO_ROOT/kubernetes/demo/demo-service.yaml"

echo "[3/5] Generating scoped Kubernetes kubeconfig in $CONF_DIR..."
mkdir -p "$CONF_DIR"
chmod 700 "$CONF_DIR"
SA_TOKEN=$(microk8s kubectl -n cloudops-demo create token open-cloudops-controller --duration=720h)
APISERVER=$(microk8s kubectl config view --minify -o jsonpath='{.clusters[0].cluster.server}')
microk8s kubectl config view --raw --minify -o jsonpath='{.clusters[0].cluster.certificate-authority-data}' | base64 -d > "$CONF_DIR/k8s-ca.crt"
cat > "$CONF_DIR/kubeconfig" <<EOF
apiVersion: v1
kind: Config
clusters:
- name: microk8s-local
  cluster:
    certificate-authority: $CONF_DIR/k8s-ca.crt
    server: $APISERVER
contexts:
- name: cloudops-scoped
  context:
    cluster: microk8s-local
    namespace: cloudops-demo
    user: open-cloudops-controller
current-context: cloudops-scoped
users:
- name: open-cloudops-controller
  user:
    token: $SA_TOKEN
EOF
chmod 600 "$CONF_DIR/kubeconfig" "$CONF_DIR/k8s-ca.crt"

echo "[4/5] Configuring loopback-only LXD TLS (127.0.0.1:8443) and restricted client cert..."
lxc config set core.https_address 127.0.0.1:8443
if [ ! -f "$CONF_DIR/lxd-client.crt" ] || [ ! -f "$CONF_DIR/lxd-client.key" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 365 \
    -subj "/CN=open-cloudops-client" \
    -keyout "$CONF_DIR/lxd-client.key" \
    -out "$CONF_DIR/lxd-client.crt" >/dev/null 2>&1
  chmod 600 "$CONF_DIR/lxd-client.key"
fi
if ! lxc config trust list --format csv | grep -q "open-cloudops-client"; then
  lxc config trust add "$CONF_DIR/lxd-client.crt" --name open-cloudops-client --restricted --projects default
fi
sudo cp /var/snap/lxd/common/lxd/server.crt "$CONF_DIR/lxd-ca.crt"
sudo chown "$USER:$USER" "$CONF_DIR/lxd-ca.crt"
chmod 644 "$CONF_DIR/lxd-ca.crt"

echo "[5/5] Writing local .env (preserving existing .env if present)..."
ENV_FILE="$REPO_ROOT/.env"
if [ ! -f "$ENV_FILE" ]; then
  GENERATED_TOKEN=$(openssl rand -hex 24)
  cat > "$ENV_FILE" <<EOF
APP_ENV=development
APP_HOST=127.0.0.1
APP_PORT=8000
LOG_LEVEL=INFO
CLOUDOPS_DEMO_MODE=false
CLOUDOPS_API_TOKEN=$GENERATED_TOKEN
KUBE_NAMESPACE=cloudops-demo
KUBECONFIG_PATH=$CONF_DIR/kubeconfig
CLOUDOPS_ALLOWED_IMAGES=nginx:1.27.3-alpine,nginx:1.27-alpine,hashicorp/http-echo:1.0.0
CLOUDOPS_MAX_REPLICAS=5
LXD_API_URL=https://127.0.0.1:8443
LXD_PROJECT=default
LXD_VERIFY_TLS=true
LXD_CA_CERT_PATH=$CONF_DIR/lxd-ca.crt
LXD_CLIENT_CERT_PATH=$CONF_DIR/lxd-client.crt
LXD_CLIENT_KEY_PATH=$CONF_DIR/lxd-client.key
VITE_API_PROXY_TARGET=http://127.0.0.1:8000
EOF
  chmod 600 "$ENV_FILE"
  echo "Created $ENV_FILE with a fresh random CLOUDOPS_API_TOKEN."
else
  echo "Existing $ENV_FILE preserved."
fi

echo "Bootstrap complete. Start backend & frontend or inspect CLOUDOPS_API_TOKEN in $ENV_FILE."
