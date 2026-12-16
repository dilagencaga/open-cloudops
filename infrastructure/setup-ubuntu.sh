#!/usr/bin/env bash
set -euo pipefail

# Reproducible Day 1-2 host setup for Ubuntu 24.04 LTS (native or WSL2 with systemd)
# Configures LXD, MicroK8s, and Docker Engine + Compose v2.

echo "[1/4] Installing Docker Engine and Compose v2..."
sudo apt-get update -qq
sudo apt-get install -y -qq docker.io docker-compose-v2
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER" || true

echo "[2/4] Installing and initializing LXD..."
if ! command -v lxc >/dev/null 2>&1; then
  sudo snap install lxd
fi
sudo lxd init --auto || true
sudo usermod -aG lxd "$USER" || true

if [ -e /dev/kvm ]; then
  echo "KVM detected: launching LXD VM (cloudops-k8s)..."
  lxc info cloudops-k8s >/dev/null 2>&1 || lxc launch ubuntu:24.04 cloudops-k8s --vm -c limits.cpu=2 -c limits.memory=4GB
else
  echo "No /dev/kvm detected (e.g., WSL2): launching LXD system container inventory (cloudops-node-01)..."
  lxc info cloudops-node-01 >/dev/null 2>&1 || lxc launch ubuntu:24.04 cloudops-node-01 -c limits.cpu=1 -c limits.memory=1GB
fi

echo "[3/4] Installing MicroK8s and enabling core addons..."
if ! command -v microk8s >/dev/null 2>&1; then
  sudo snap install microk8s --classic
fi
sudo usermod -aG microk8s "$USER" || true
sudo microk8s status --wait-ready
sudo microk8s enable dns
sudo microk8s enable hostpath-storage
sudo microk8s enable rbac

echo "[4/4] Verification:"
lxc list
sudo microk8s kubectl get nodes
sudo microk8s kubectl get pods -A
docker --version
docker compose version
