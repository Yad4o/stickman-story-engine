"""Error type shared by all image providers."""
from __future__ import annotations

FATAL_KINDS = {"no_key", "invalid_key", "no_free_quota", "rate_limited"}   # stop using this provider for the run


class ImageError(RuntimeError):
    """kind: no_key | invalid_key | no_free_quota | rate_limited | blocked | server | other"""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind = kind
        self.status = status
