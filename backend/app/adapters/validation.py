from app.config import Settings
from app.errors import ValidationError


def validate_create_params(settings: Settings, image: str, replicas: int) -> None:
    """Validate deployment image allowlist and initial replica bounds."""
    if image not in settings.cloudops_allowed_images:
        raise ValidationError(f"Image '{image}' is not in the allowed image list")
    if replicas < 1 or replicas > settings.cloudops_max_replicas:
        raise ValidationError(
            f"Replicas must be between 1 and {settings.cloudops_max_replicas}"
        )


def validate_scale_params(settings: Settings, replicas: int) -> None:
    """Validate target scale replica bounds."""
    if replicas < 0 or replicas > settings.cloudops_max_replicas:
        raise ValidationError(
            f"Replicas must be between 0 and {settings.cloudops_max_replicas}"
        )


def validate_tail_lines(tail_lines: int) -> None:
    """Validate pod log tail_lines bounds."""
    if tail_lines < 1 or tail_lines > 500:
        raise ValidationError("tail_lines must be between 1 and 500")
