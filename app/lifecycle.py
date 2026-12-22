"""Small, deterministic helpers for UI processing lifecycle feedback."""


def operation_status_message(operation: str, succeeded: bool, has_existing_svg: bool) -> str:
    """Describe the current operation outcome without mistaking stale output for success."""
    if succeeded:
        return f"{operation} finished successfully."
    if has_existing_svg:
        return f"{operation} failed. The previous SVG is unchanged."
    return f"{operation} failed; no SVG was produced."
