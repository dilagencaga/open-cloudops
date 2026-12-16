# Security Policy

## Supported Versions
`v0.1.x` (active MVP development).

## Security Principles
- Browser clients never receive Kubernetes ServiceAccount tokens or LXD client certificates.
- Kubernetes operations are scoped via namespaced RBAC to `cloudops-demo`.
- LXD REST API access uses TLS verification and read-only inventory exposure.
- Container images run as non-root users with explicit resource limits and secret externalization.
- Sensitive values in logs and error responses are masked; stack traces are never exposed via API errors.

## Reporting a Vulnerability
Please do not open public issues for security vulnerabilities. Report suspected vulnerabilities privately via GitHub Security Advisories or direct maintainer contact with reproduction steps and impact details.
