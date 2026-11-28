"""The plate-picture rasterizer before 2026.11.28.4 (one triangle at a time, in Python): the reference the
vectorized thumbs._raster must reproduce pixel for pixel."""
import math

import numpy as np

from print3d_translator.thumbs import LIGHT, _hex


def raster_loop(objects: list[dict], to_view, fit_lo, fit_hi, size: int, cull_up: bool) -> dict:
    """z-buffer render. to_view(points (n,3)) -> view coordinates (x right, y up, z toward the viewer).
    fit_lo/fit_hi: the view-space (x, y) box mapped onto the image (kept square, centred)."""
    span = max(fit_hi[0] - fit_lo[0], fit_hi[1] - fit_lo[1], 1e-9)
    scale = (size - 1) / span
    ox = (size - 1 - (fit_hi[0] - fit_lo[0]) * scale) / 2
    oy = (size - 1 - (fit_hi[1] - fit_lo[1]) * scale) / 2
    zbuf = np.full((size, size), -np.inf)
    lit = np.zeros((size, size, 3))
    flat = np.zeros((size, size, 3))
    ids = np.zeros((size, size), dtype=np.int64)
    alpha = np.zeros((size, size), dtype=np.uint8)
    for o in objects:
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
        lam = 0.30 + 0.70 * np.clip(n @ LIGHT, 0, 1)
        px = ox + (V[:, :, 0] - fit_lo[0]) * scale
        py = (size - 1) - (oy + (V[:, :, 1] - fit_lo[1]) * scale)
        for k in range(len(V)):
            x, y, z = px[k], py[k], V[k, :, 2]
            i0, i1 = int(max(math.floor(x.min()), 0)), int(min(math.ceil(x.max()), size - 1))
            j0, j1 = int(max(math.floor(y.min()), 0)), int(min(math.ceil(y.max()), size - 1))
            if i1 < i0 or j1 < j0:
                continue
            d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if abs(d) < 1e-12:
                continue
            X, Y = np.meshgrid(np.arange(i0, i1 + 1) + 0.0, np.arange(j0, j1 + 1) + 0.0)
            w0 = ((y[1] - y[2]) * (X - x[2]) + (x[2] - x[1]) * (Y - y[2])) / d
            w1 = ((y[2] - y[0]) * (X - x[2]) + (x[0] - x[2]) * (Y - y[2])) / d
            w2 = 1 - w0 - w1
            inside = (w0 >= -1e-6) & (w1 >= -1e-6) & (w2 >= -1e-6)
            if not inside.any():
                continue
            zz = w0 * z[0] + w1 * z[1] + w2 * z[2]
            sub = zbuf[j0:j1 + 1, i0:i1 + 1]
            win = inside & (zz > sub)
            if not win.any():
                continue
            sub[win] = zz[win]
            lit[j0:j1 + 1, i0:i1 + 1][win] = col * lam[k]
            flat[j0:j1 + 1, i0:i1 + 1][win] = col
            ids[j0:j1 + 1, i0:i1 + 1][win] = int(o.get("identify_id") or 0)
            alpha[j0:j1 + 1, i0:i1 + 1][win] = 255

    def rgba(rgb):
        out = np.zeros((size, size, 4), dtype=np.uint8)
        out[..., :3] = np.clip(rgb, 0, 255).astype(np.uint8)
        out[..., 3] = alpha
        return out

    pick = np.zeros((size, size, 4), dtype=np.uint8)
    pick[..., 0], pick[..., 1], pick[..., 2] = ids & 255, (ids >> 8) & 255, (ids >> 16) & 255
    pick[..., 3] = alpha
    return {"lit": rgba(lit), "flat": rgba(flat), "pick": pick}
