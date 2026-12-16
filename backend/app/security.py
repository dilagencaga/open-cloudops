import logging
import re
import secrets

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import Settings, get_settings
from app.errors import UnauthorizedError

logger = logging.getLogger("open_cloudops.audit")
bearer_scheme = HTTPBearer(auto_error=False)

_SENSITIVE_PATTERNS = [
    (re.compile(r"(?i)(authorization:\s*bearer\s+)[^\s]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|token|api_key|apikey|client_key|private_key)\b\s*[:=]\s*(['\"]?)[^\s,;'\"]+\2"
        ),
        r"\1=[REDACTED]",
    ),
    (
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"
        ),
        "[REDACTED PRIVATE KEY]",
    ),
]


def mask_sensitive_text(text: str) -> str:
    """Mask tokens, passwords, and private keys before returning logs or writing audit entries."""
    masked = text
    for pattern, replacement in _SENSITIVE_PATTERNS:
        masked = pattern.sub(replacement, masked)
    return masked


def require_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> str:
    """Validate MVP server-side Bearer token with constant-time comparison."""
    expected = settings.cloudops_api_token
    if not expected:
        raise UnauthorizedError("API token is not configured on the server")
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing or invalid Bearer token")
    if not secrets.compare_digest(credentials.credentials, expected):
        raise UnauthorizedError("Invalid authentication credentials")
    return "authenticated-operator"


def record_audit_event(
    request_id: str,
    actor: str,
    action: str,
    resource: str,
    outcome: str,
    detail: str = "",
) -> None:
    """Log a sanitized audit event without exposing secrets."""
    safe_detail = mask_sensitive_text(detail) if detail else ""
    logger.info(
        "audit request_id=%s actor=%s action=%s resource=%s outcome=%s detail=%s",
        request_id,
        actor,
        action,
        resource,
        outcome,
        safe_detail,
    )
