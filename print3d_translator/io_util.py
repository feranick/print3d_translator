"""io_util.py — pure-stdlib JSON I/O and scalar/list coercion helpers (leaf module, zero internal imports)."""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

_MISSING = object()


def _is_numpy(o) -> bool:
    return getattr(type(o), "__module__", "").startswith("numpy")


def clean(o):
    """Recursively convert values into strict JSON-safe primitives (inf/nan -> None, Path -> str,
    numpy scalars/arrays -> Python ints/floats/lists, sets/tuples -> lists)."""
    if o is None or isinstance(o, (bool, str)):
        return o
    if isinstance(o, int):
        return o
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, Path):
        return str(o)
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set)):
        return [clean(v) for v in o]
    if _is_numpy(o):
        if hasattr(o, "tolist"):
            return clean(o.tolist())
        if hasattr(o, "item"):
            return clean(o.item())
    return str(o)


def read_json(path: str | Path, default=_MISSING):
    """Read a UTF-8 JSON file. If `default` is provided, return it when the file is missing."""
    p = Path(path)
    if default is not _MISSING and not p.is_file():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(path: str | Path, data, *, indent: int = 1, sort_keys: bool = False,
               ensure_ascii: bool = True) -> Path:
    """Atomically write JSON via a sibling .tmp file and os.replace."""
    p = Path(path)
    tmp = p.with_name(f"{p.name}.{os.getpid()}.tmp")
    text = json.dumps(clean(data), indent=indent, sort_keys=sort_keys, ensure_ascii=ensure_ascii) + "\n"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)
    return p


def first(v, default=None):
    """First element of a list or comma-separated numeric/scalar string."""
    if isinstance(v, list):
        v = v[0] if v else default
    if isinstance(v, str) and ("," in v) and not v.replace(",", "").replace(".", "").replace("-", "").isalpha():
        v = v.split(",")[0]
    return default if v in (None, "") else v


def to_float(v, default: float | None = 0.0) -> float | None:
    """Coerce a scalar, list, or percentage string to float; return `default` on failure."""
    v = first(v, default)
    if v is None:
        return None if default is None else float(default)
    try:
        return float(str(v).rstrip("%"))
    except (TypeError, ValueError):
        return None if default is None else float(default)


def split_list(v) -> list:
    """List from a list or comma-separated string (None/empty -> [])."""
    if isinstance(v, list):
        return v
    if v is None or v == "":
        return []
    return str(v).split(",")


def as_list(v) -> list:
    """Ensure a value is wrapped in a list without splitting strings."""
    return v if isinstance(v, list) else [v]
