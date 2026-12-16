# ADR-001: LXD Inventory & Local Runtime Selection (WSL2 Fallback)

- **Status:** Accepted
- **Date:** 2026-12-16

## Context
Open CloudOps manages workloads running on MicroK8s while exposing a read-only LXD instance inventory via FastAPI. The reference hardware plan assumes a native Ubuntu 24.04 host with KVM hardware virtualization (`lxc launch ... --vm`) running MicroK8s inside an LXD VM.

On the development workstation (Windows 10 Pro, 16 GB RAM), `/dev/kvm` is not exposed inside WSL2 Ubuntu 24.04.

## Decision
1. Use **WSL2 Ubuntu 24.04 LTS** with `systemd=true` enabled in `/etc/wsl.conf`.
2. Run **MicroK8s (`1.35/stable`)** directly on the Ubuntu 24.04 host/WSL2 environment with `dns` and `hostpath-storage` enabled.
3. Run **LXD (`6/stable`)** alongside MicroK8s using system containers (e.g., `cloudops-node-01`) for the read-only LXD REST API inventory instead of nested KVM virtual machines.
4. Keep **Docker Engine + Compose v2** on the Ubuntu host solely for local OCI image builds and compose smoke tests, separate from MicroK8s's `containerd` runtime.

## Alternatives Considered
- **Full Hyper-V / VirtualBox Ubuntu VM with nested virtualization:** Rejected for the 16 GB RAM workstation because running Windows host + full VM + nested LXD VM leaves insufficient headroom for MicroK8s, observability, and browser E2E tests.
- **Mocking LXD completely:** Rejected because real LXD TLS API integration and inventory inspection are core MVP requirements.

## Consequences
- Positive: Low memory overhead, native `snap` (`lxd`, `microk8s`) and Docker Engine compatibility, reproducible via `infrastructure/setup-ubuntu.sh`.
- Negative: LXD instances on this workstation have `type: container` rather than `type: virtual-machine`; the FastAPI LXD adapter handles both container and VM instance types uniformly via the LXD `/1.0/instances` API.
- Reversibility: Deploying on a bare-metal/KVM Ubuntu host requires no application code changes—only launching `--vm` instances in LXD.
