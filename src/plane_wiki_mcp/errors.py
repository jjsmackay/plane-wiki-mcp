"""Turn Plane SDK errors into tool errors the model can act on."""

from __future__ import annotations

from collections.abc import Callable

from fastmcp.exceptions import ToolError
from plane.errors.errors import HttpError


def plane_error(action: str, exc: HttpError) -> ToolError:
    # HttpError.__str__ already normalises Plane's error body shapes.
    return ToolError(f"{action} failed (HTTP {exc.status_code}): {exc}")


def call[T](action: str, fn: Callable[[], T]) -> T:
    """Run a Plane SDK call, turning an HttpError into a ToolError naming ``action``."""
    try:
        return fn()
    except HttpError as exc:
        raise plane_error(action, exc) from exc
