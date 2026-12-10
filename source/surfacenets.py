"""Iso-surfaces of a scalar volume by naive surface nets (one vertex per boundary cell, quads across boundary edges),
vectorised in numpy, plus Taubin smoothing and vertex normals. No dependency beyond numpy.

Coordinates come out in voxel units (i, j, k) of the volume passed in.
"""
from __future__ import annotations

import numpy as np

#  The 12 edges of a unit cell, as pairs of corner offsets.
_CORNERS = np.array([[i, j, k] for k in (0, 1) for j in (0, 1) for i in (0, 1)])
_EDGES = np.array([(a, b) for a in range(8) for b in range(a + 1, 8)
                   if np.abs(_CORNERS[a] - _CORNERS[b]).sum() == 1])


def surface_nets(field: np.ndarray, iso: float) -> tuple[np.ndarray, np.ndarray]:
    """Vertices (n, 3) float64 in voxel units and triangles (m, 3) int64, wound so normals point to lower values."""
    f = field.astype(np.float32)
    inside = f > iso
    X, Y, Z = f.shape
    # corner values of every cell
    cv = np.stack([f[c[0]:X - 1 + c[0], c[1]:Y - 1 + c[1], c[2]:Z - 1 + c[2]] for c in _CORNERS], axis=-1)
    ci = cv > iso
    active = ci.any(-1) & ~ci.all(-1)
    cells = np.argwhere(active)
    vals = cv[active]                                    # (n, 8)
    ins = vals > iso
    a, b = _EDGES[:, 0], _EDGES[:, 1]
    va, vb = vals[:, a], vals[:, b]
    cross = ins[:, a] != ins[:, b]                       # (n, 12)
    t = np.where(cross, (iso - va) / np.where(va == vb, 1, vb - va), 0)
    pa, pb = _CORNERS[a][None].astype(float), _CORNERS[b][None].astype(float)
    pts = pa + t[..., None] * (pb - pa)                  # (n, 12, 3)
    w = cross[..., None]
    verts = cells + (pts * w).sum(1) / w.sum(1)
    index = -np.ones(active.shape, np.int64)
    index[tuple(cells.T)] = np.arange(len(cells))

    tris = []
    for axis in range(3):
        # grid edges along `axis` from point p to p + e_axis, with a sign change
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[axis] = slice(0, -1)
        sl1[axis] = slice(1, None)
        e0, e1 = inside[tuple(sl0)], inside[tuple(sl1)]
        change = e0 != e1
        u, v = [d for d in range(3) if d != axis]
        # the four cells around the edge need indices p-1 and p along u and v
        p = np.argwhere(change)
        ok = (p[:, u] >= 1) & (p[:, v] >= 1) & (p[:, u] <= inside.shape[u] - 2) & (p[:, v] <= inside.shape[v] - 2)
        p = p[ok]
        flip = e0[tuple(p.T)]                            # inside -> outside along +axis
        def cell(du, dv):
            q = p.copy()
            q[:, u] -= du
            q[:, v] -= dv
            return index[tuple(q.T)]
        c00, c10, c11, c01 = cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)
        quad = np.stack([c00, c10, c11, c01], 1)
        # orientation: (u, v, axis) right-handed or not, then the direction of the sign change
        rh = (u, v, axis) in ((0, 1, 2), (1, 2, 0), (2, 0, 1))
        rev = flip ^ (not rh)
        quad[rev] = quad[rev][:, ::-1]
        tris.append(quad[:, [0, 1, 2]])
        tris.append(quad[:, [0, 2, 3]])
    tri = np.vstack(tris)
    tri = tri[(tri >= 0).all(1)]
    return verts, tri


def taubin(v: np.ndarray, t: np.ndarray, steps: int = 10, lam: float = 0.5, mu: float = -0.53,
           clamp: float | None = None) -> np.ndarray:
    """Taubin smoothing; with clamp, no vertex ends further than clamp from where it started."""
    e = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.unique(np.vstack([e, e[:, ::-1]]), axis=0)
    deg = np.bincount(e[:, 0], minlength=len(v)).astype(float)[:, None]
    deg[deg == 0] = 1
    v0 = v.copy()
    for k in range(steps * 2):
        s = np.zeros_like(v)
        np.add.at(s, e[:, 0], v[e[:, 1]])
        v = v + (lam if k % 2 == 0 else mu) * (s / deg - v)
        if clamp is not None:
            d = v - v0
            n = np.linalg.norm(d, axis=1, keepdims=True)
            v = np.where(n > clamp, v0 + d * (clamp / np.maximum(n, 1e-9)), v)
    return v


def normals(v: np.ndarray, t: np.ndarray) -> np.ndarray:
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = np.zeros_like(v)
    for c in range(3):
        np.add.at(n, t[:, c], fn)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def compact(v: np.ndarray, t: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    used = np.unique(t)
    remap = -np.ones(len(v), np.int64)
    remap[used] = np.arange(len(used))
    return v[used], remap[t]
