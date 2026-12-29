"""Stable identities shared by analysis and literary review records."""

import hashlib
import json
from datetime import date, datetime, time
from typing import Any


def review_digest(value: Any) -> str:
    """Keep the original review encoding, including dates from project settings."""
    def encode(item: Any) -> str:
        if isinstance(item, (date, datetime, time)):
            return item.isoformat()
        raise TypeError(f"Unsupported analysis context type: {type(item).__name__}")

    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":"), default=encode).encode()).hexdigest()
