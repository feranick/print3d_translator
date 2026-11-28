"""Tests for io_util leaf module and single-source version configuration."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from print3d_translator import __version__, io_util as IO


def test_clean_handles_numpy_nan_path_and_containers():
    data = {
        "i": np.int64(7),
        "f": np.float32(1.5),
        "nan": float("nan"),
        "inf": np.float64("inf"),
        "arr": np.array([1.0, float("nan"), 3.0]),
        "path": Path("/tmp/test.stl"),
        "flag": True,
        "tup": (1, 2),
    }
    cleaned = IO.clean(data)
    assert cleaned["i"] == 7 and type(cleaned["i"]) is int
    assert cleaned["f"] == pytest.approx(1.5) and type(cleaned["f"]) is float
    assert cleaned["nan"] is None
    assert cleaned["inf"] is None
    assert cleaned["arr"] == [1.0, None, 3.0]
    assert cleaned["path"] == "/tmp/test.stl"
    assert cleaned["flag"] is True
    assert cleaned["tup"] == [1, 2]


def test_write_and_read_json_atomic(tmp_path):
    p = tmp_path / "out.json"
    IO.write_json(p, {"a": np.int32(3), "b": math.nan, "c": [1, 2]})
    assert IO.read_json(p) == {"a": 3, "b": None, "c": [1, 2]}
    assert not list(tmp_path.glob("*.tmp"))
    assert IO.read_json(tmp_path / "missing.json", {"fallback": True}) == {"fallback": True}


def test_scalar_and_list_coercion():
    assert IO.first(["220", "210"]) == "220"
    assert IO.first("220,210") == "220"
    assert IO.first([], "x") == "x"
    assert IO.to_float(["15%"]) == 15.0
    assert IO.to_float("bad", 0.4) == 0.4
    assert IO.to_float("bad", None) is None
    assert IO.split_list("a,b,c") == ["a", "b", "c"]
    assert IO.split_list("") == []
    assert IO.as_list("x") == ["x"]
    assert IO.as_list(["x"]) == ["x"]


def test_single_source_version():
    root = Path(__file__).resolve().parent.parent
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    assert 'dynamic = ["version"]' in pyproject
    assert 'attr = "print3d_translator.__version__"' in pyproject
    assert __version__.count(".") == 3


def test_get_vendor_caches_and_invalidates(tmp_path):
    import os
    from print3d_translator import profiles as P

    P.get_vendor.cache_clear()
    (tmp_path / "BBL" / "machine").mkdir(parents=True)
    IO.write_json(tmp_path / "BBL" / "machine" / "m.json", {"name": "M", "vals": ["1"]})
    idx = tmp_path / "BBL.json"
    IO.write_json(idx, {"version": "1.0.0.0", "machine_list": [{"name": "M", "sub_path": "machine/m.json"}]})

    v1 = P.get_vendor(tmp_path)
    v2 = P.get_vendor(tmp_path)
    assert v1 is v2

    # flatten() returns independent deep copies
    c1 = v1.flatten("M")
    c2 = v1.flatten("M")
    c1["vals"].append("2")
    assert c2["vals"] == ["1"]

    # modifying BBL.json mtime invalidates cache
    st = idx.stat()
    os.utime(idx, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    v3 = P.get_vendor(tmp_path)
    assert v3 is not v1
