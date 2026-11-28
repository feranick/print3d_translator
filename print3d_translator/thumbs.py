"""thumbs.py — the plate pictures a Bambu .gcode.3mf carries, rendered from our own placed meshes (the
OrcaSlicer 2.4.2 CLI cannot render them), as OrcaSlicer's GUI export has them (spike S4):

  plate_1.png          isometric view of the parts, zoomed to fit, lit (what the printer and Handy show)
  plate_1_small.png    the same, 128 x 128
  plate_no_light_1.png the isometric view, flat colours
  top_1.png            top orthographic view of the whole bed (the printer draws skip-object picks on it)
  pick_1.png           the top view with each object painted in a colour that encodes its identify_id
                       (R = id & 255, G = id >> 8 & 255, B = id >> 16 & 255, A = 255), transparent elsewhere

512 x 512 RGBA (the small one 128 x 128). Pure numpy z-buffer rasterizer; PNGs written with zlib.
"""
from __future__ import annotations

import math
import struct
import zlib

import numpy as np

SIZE = 512
LIGHT = np.array([-0.35, -0.55, 0.76])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def png(rgba: np.ndarray) -> bytes:
    """(h, w, 4) uint8 -> PNG bytes (colour type 6, filter 0)."""
    h, w, _ = rgba.shape
    raw = b"".join(b"\x00" + rgba[y].tobytes() for y in range(h))

    def chunk(t: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def _hex(c: str) -> np.ndarray:
    c = (c or "#808080").lstrip("#")
    return np.array([int(c[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


CANDIDATES = 2_000_000     # (triangle, pixel) pairs tested at once: bounds the memory of one batch


def _raster(objects: list[dict], to_view, fit_lo, fit_hi, size: int, cull_up: bool) -> dict:
    """z-buffer render. to_view(points (n,3)) -> view coordinates (x right, y up, z toward the viewer).
    fit_lo/fit_hi: the view-space (x, y) box mapped onto the image (kept square, centred).

    Vectorized: the triangles are grouped by the size of their pixel bounding box (1, 2, 4, ... px), and each
    group is tested against all pixels of its box at once (barycentric coordinates, as before). A pixel takes
    the nearest candidate, and on equal depth the triangle drawn first (its index is kept per pixel across
    batches), so the result equals drawing the triangles one by one in order (tests/thumbs_reference.py).
    A 500,000-triangle part takes about a second instead of 15."""
    span = max(fit_hi[0] - fit_lo[0], fit_hi[1] - fit_lo[1], 1e-9)
    scale = (size - 1) / span
    ox = (size - 1 - (fit_hi[0] - fit_lo[0]) * scale) / 2
    oy = (size - 1 - (fit_hi[1] - fit_lo[1]) * scale) / 2
    npx = size * size
    zbuf = np.full(npx, -np.inf)
    tbuf = np.full(npx, np.iinfo(np.int64).max)          # the triangle that drew each pixel (ties: the earlier)
    lit = np.zeros((npx, 3))
    flat = np.zeros((npx, 3))
    ids = np.zeros(npx, dtype=np.int64)
    alpha = np.zeros(npx, dtype=np.uint8)
    PX, PY, Z, LAM, COL, IDS = [], [], [], [], [], []
    for o in objects:                                   # every triangle of the plate, in drawing order
        tri = np.asarray(o["tri"], dtype=float)
        col = _hex(o.get("color"))
        n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        ln = np.linalg.norm(n, axis=1)
        ok = ln > 0
        tri, n = tri[ok], n[ok] / ln[ok, None]
        V = to_view(tri.reshape(-1, 3)).reshape(-1, 3, 3)
        vn = to_view(n + 0.0, normal=True)
        facing = vn[:, 2] > 1e-9 if cull_up else np.ones(len(V), dtype=bool)
        V, n = V[facing], n[facing]
        PX.append(ox + (V[:, :, 0] - fit_lo[0]) * scale)
        PY.append((size - 1) - (oy + (V[:, :, 1] - fit_lo[1]) * scale))
        Z.append(V[:, :, 2])
        LAM.append(0.30 + 0.70 * np.clip(n @ LIGHT, 0, 1))
        COL.append(np.repeat(col[None, :], len(V), axis=0))
        IDS.append(np.full(len(V), int(o.get("identify_id") or 0), dtype=np.int64))
    if PX:
        px, py, z = np.concatenate(PX), np.concatenate(PY), np.concatenate(Z)
        lam, cols, oid = np.concatenate(LAM), np.concatenate(COL), np.concatenate(IDS)
        i0 = np.maximum(np.floor(px.min(axis=1)), 0).astype(np.int64)
        i1 = np.minimum(np.ceil(px.max(axis=1)), size - 1).astype(np.int64)
        j0 = np.maximum(np.floor(py.min(axis=1)), 0).astype(np.int64)
        j1 = np.minimum(np.ceil(py.max(axis=1)), size - 1).astype(np.int64)
        d = (py[:, 1] - py[:, 2]) * (px[:, 0] - px[:, 2]) + (px[:, 2] - px[:, 1]) * (py[:, 0] - py[:, 2])
        keep = (i1 >= i0) & (j1 >= j0) & (np.abs(d) >= 1e-12)
        bw, bh = i1 - i0 + 1, j1 - j0 + 1
        side = np.where(keep, np.maximum(bw, bh), 0)
        cls = np.zeros(len(side), dtype=np.int64)
        cls[keep] = np.ceil(np.log2(side[keep])).astype(np.int64)
        idx_all = np.arange(len(side))
        for c in np.unique(cls[keep]):
            s = 1 << int(c)
            members = idx_all[keep & (cls == c)]
            step = max(1, CANDIDATES // (s * s))
            dy, dx = np.divmod(np.arange(s * s), s)
            for b0 in range(0, len(members), step):
                t = members[b0:b0 + step]
                X = i0[t, None] + dx[None, :]
                Y = j0[t, None] + dy[None, :]
                inbox = (dx[None, :] < bw[t, None]) & (dy[None, :] < bh[t, None])
                x, y, zt, dt = px[t], py[t], z[t], d[t]
                w0 = ((y[:, 1, None] - y[:, 2, None]) * (X - x[:, 2, None])
                      + (x[:, 2, None] - x[:, 1, None]) * (Y - y[:, 2, None])) / dt[:, None]
                w1 = ((y[:, 2, None] - y[:, 0, None]) * (X - x[:, 2, None])
                      + (x[:, 0, None] - x[:, 2, None]) * (Y - y[:, 2, None])) / dt[:, None]
                w2 = 1 - w0 - w1
                inside = inbox & (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
                if not inside.any():
                    continue
                zz = w0 * zt[:, 0, None] + w1 * zt[:, 1, None] + w2 * zt[:, 2, None]
                ti = np.broadcast_to(t[:, None], X.shape)[inside]
                p = (Y * size + X)[inside]
                zc = zz[inside]
                order = np.lexsort((ti, -zc, p))            # per pixel: nearest first, then the earliest triangle
                p, zc, ti = p[order], zc[order], ti[order]
                first = np.ones(len(p), dtype=bool)
                first[1:] = p[1:] != p[:-1]
                p, zc, ti = p[first], zc[first], ti[first]
                zb = zbuf[p]
                win = (zc > zb) | ((zc == zb) & (ti < tbuf[p]))
                p, zc, ti = p[win], zc[win], ti[win]
                zbuf[p] = zc
                tbuf[p] = ti
                lit[p] = cols[ti] * lam[ti, None]
                flat[p] = cols[ti]
                ids[p] = oid[ti]
                alpha[p] = 255

    def rgba(rgb):
        out = np.zeros((size, size, 4), dtype=np.uint8)
        out[..., :3] = np.clip(rgb.reshape(size, size, 3), 0, 255).astype(np.uint8)
        out[..., 3] = alpha.reshape(size, size)
        return out

    idg = ids.reshape(size, size)
    pick = np.zeros((size, size, 4), dtype=np.uint8)
    pick[..., 0], pick[..., 1], pick[..., 2] = idg & 255, (idg >> 8) & 255, (idg >> 16) & 255
    pick[..., 3] = alpha.reshape(size, size)
    return {"lit": rgba(lit), "flat": rgba(flat), "pick": pick}


def _iso():
    """View rotation: looking down at 35 degrees from the front-left, as OrcaSlicer's plate thumbnail."""
    az, el = math.radians(-35.0), math.radians(-55.0)
    Rz = np.array([[math.cos(az), -math.sin(az), 0], [math.sin(az), math.cos(az), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, math.cos(el), -math.sin(el)], [0, math.sin(el), math.cos(el)]])
    R = Rx @ Rz
    return lambda p, normal=False: p @ R.T


def render(objects: list[dict], bed: np.ndarray, size: int = SIZE) -> dict:
    """objects: [{tri (placed, bed coordinates), color '#RRGGBB', identify_id}]. bed: (n, 2) printable area.
    Returns {'plate', 'plate_small', 'no_light', 'top', 'pick'}: PNG bytes."""
    lo, hi = bed.min(axis=0), bed.max(axis=0)
    top = _raster(objects, lambda p, normal=False: p.copy(), lo, hi, size, cull_up=True)
    view = _iso()
    pts = np.concatenate([np.asarray(o["tri"], dtype=float).reshape(-1, 3) for o in objects])
    vp = view(pts)
    vlo, vhi = vp[:, :2].min(axis=0), vp[:, :2].max(axis=0)
    pad = 0.08 * max(vhi - vlo)
    iso = _raster(objects, view, vlo - pad, vhi + pad, size, cull_up=True)
    small = iso["lit"].reshape(size // 4, 4, size // 4, 4, 4).mean(axis=(1, 3)).astype(np.uint8)
    return {"plate": png(iso["lit"]), "plate_small": png(small), "no_light": png(iso["flat"]),
            "top": png(top["lit"]), "pick": png(top["pick"])}
