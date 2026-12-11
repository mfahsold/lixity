"""JSON serialization on the standard library, with the small subset of
orjson semantics this project relied on: non-finite floats become null,
datetimes and UUIDs serialize natively, and compact/indented output is
byte-stable. Kept dependency-free so no third-party JSON parser is in
the runtime closure.
"""

from __future__ import annotations

import datetime
import json
import math
import uuid
from typing import Any


def _sanitize(value: Any) -> Any:
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {key: _sanitize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(item) for item in value]
    return value


def _default(value: Any) -> Any:
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        return _sanitize(model_dump())
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def dumps_bytes(obj: Any, *, indent: bool = False, sort_keys: bool = False) -> bytes:
    kwargs: dict[str, Any] = {
        "ensure_ascii": False,
        "sort_keys": sort_keys,
        "indent": 2 if indent else None,
        "separators": None if indent else (",", ":"),
        "allow_nan": False,
        "default": _default,
    }
    try:
        text = json.dumps(obj, **kwargs)
    except ValueError:
        # Non-finite floats appear somewhere; sanitize them to null
        # (the former orjson behaviour) and retry on the C fast path.
        text = json.dumps(_sanitize(obj), **kwargs)
    return text.encode("utf-8")


def loads(data: bytes | str) -> Any:
    return json.loads(data)
