# 2–3 Minute Live Demo Walkthrough

Use this sequence to demonstrate Open CloudOps end-to-end against live LXD and MicroK8s.

## Pre-Flight (30 seconds before recording)
1. Ensure WSL2 Ubuntu 24.04 services are healthy:
   ```bash
   sudo microk8s status --wait-ready
   lxc list
   ```
2. Start backend and frontend dev servers (or verify Helm deployment in `cloudops-system`):
   - Backend: `uvicorn app.main:app --host 0.0.0.0 --port 8000` (with local `dev.env`)
   - Frontend: `npm run dev -- --port 5173 --host 127.0.0.1`
3. Open `http://127.0.0.1:5173/` in browser.

## Demo Script (~2.5 minutes)

1. **0:00–0:25 | Architecture & Health Check**
   - Show the **Platform Health & Connectivity** tiles (`Control Plane: OK: ready`, `MicroK8s API: OK: ok`, `LXD TLS API: OK: ok`).
   - Point out that no cluster tokens or LXD certificates are present in the browser; authentication uses an in-memory Bearer token.
2. **0:25–0:50 | Connect & Inspect LXD + MicroK8s**
   - Enter the operator token via keyboard (`Tab` -> paste -> `Enter`).
   - Show `cloudops-node-01` in **LXD Instance Inventory (Read-Only)** and `demo-nginx` in **Kubernetes Workloads (`cloudops-demo`)**.
3. **0:50–1:30 | Deploy & Scale Workload**
   - Fill **Deploy Workload**: name `demo-web`, allowlisted image `nginx:1.27.3-alpine`, replicas `1`, and submit.
   - Show the new workload appear and open **Inspect & Logs**.
   - Scale `demo-web` to `2` replicas (`Apply Scale`) and confirm ready count updates.
4. **1:30–2:00 | Masked Logs & Destructive Confirmation**
   - Show **Pod Logs (Masked)** with pod switcher and tail-line selector.
   - Click **Delete Workload** to show the keyboard-accessible confirmation modal (`Escape` cancels, confirming deletes `demo-web` cleanly).
5. **2:00–2:30 | Security, CI & Quality Proof**
   - Briefly show [GitHub Actions CI](https://github.com/dilagencaga/open-cloudops/actions) (all 5 jobs green, GHCR images published), `v0.1.0` release, and [docs/testing-and-benchmarks.md](testing-and-benchmarks.md).
