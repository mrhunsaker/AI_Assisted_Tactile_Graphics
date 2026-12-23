"""Small, deterministic helpers for UI processing lifecycle feedback."""


def operation_status_message(operation: str, succeeded: bool, has_existing_svg: bool) -> str:
    """Describe the current operation outcome without mistaking stale output for success."""
    if succeeded:
        return f"{operation} finished successfully."
    if has_existing_svg:
        return f"{operation} failed. The previous SVG is unchanged."
    return f"{operation} failed; no SVG was produced."


def can_download_svg(svg: str | None, validation_valid: bool) -> bool:
    """Only expose an SVG download when a candidate exists and validation passed."""
    return bool(svg) and validation_valid
