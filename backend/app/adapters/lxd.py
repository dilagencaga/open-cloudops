import ssl
from typing import Any

import httpx

from app.config import Settings
from app.errors import UpstreamUnavailableError
from app.schemas import InstanceSummary


class LXDAdapter:
    """Read-only LXD REST API client with TLS verification."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _build_ssl_context(self) -> ssl.SSLContext | bool:
        if not self._settings.lxd_verify_tls:
            return False
        cafile = self._settings.lxd_ca_cert_path or None
        ctx = ssl.create_default_context(cafile=cafile)
        if self._settings.lxd_client_cert_path and self._settings.lxd_client_key_path:
            ctx.load_cert_chain(
                certfile=self._settings.lxd_client_cert_path,
                keyfile=self._settings.lxd_client_key_path,
            )
        return ctx

    def _build_client(self) -> httpx.AsyncClient:
        verify = self._build_ssl_context()
        return httpx.AsyncClient(
            base_url=self._settings.lxd_api_url.rstrip("/"),
            verify=verify,
            timeout=self._settings.lxd_timeout_seconds,
        )

    @staticmethod
    def _extract_ipv4(instance: dict[str, Any]) -> list[str]:
        state = instance.get("state") or {}
        network = state.get("network") or {}
        ips: list[str] = []
        for iface_name, iface in network.items():
            if iface_name == "lo" or not isinstance(iface, dict):
                continue
            for addr in iface.get("addresses") or []:
                if addr.get("family") == "inet" and addr.get("address"):
                    ips.append(addr["address"])
        return ips

    @classmethod
    def _map_instance(cls, raw: dict[str, Any]) -> InstanceSummary:
        config = raw.get("config") or {}
        return InstanceSummary(
            name=raw.get("name", "unknown"),
            status=str(raw.get("status", "Unknown")),
            type=str(raw.get("type", "container")),
            architecture=raw.get("architecture"),
            cpu_limit=config.get("limits.cpu"),
            memory_limit=config.get("limits.memory"),
            ipv4=cls._extract_ipv4(raw),
            created_at=raw.get("created_at"),
        )

    async def check_ready(self) -> bool:
        try:
            async with self._build_client() as client:
                resp = await client.get("/1.0")
                return resp.status_code == 200
        except (httpx.HTTPError, OSError, ssl.SSLError):
            return False

    async def list_instances(self) -> list[InstanceSummary]:
        params = {"recursion": 2, "project": self._settings.lxd_project}
        try:
            async with self._build_client() as client:
                resp = await client.get("/1.0/instances", params=params)
        except (httpx.HTTPError, OSError, ssl.SSLError) as exc:
            raise UpstreamUnavailableError(
                "Unable to reach LXD API over TLS"
            ) from exc

        if resp.status_code >= 400:
            raise UpstreamUnavailableError(
                f"LXD API returned upstream status {resp.status_code}"
            )

        payload = resp.json()
        raw_items = payload.get("metadata") or []
        return [self._map_instance(item) for item in raw_items]
