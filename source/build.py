"""The shared base for the brain explorer, built from Carto's own ICBM152 data, written into one HTML page.

Anatomy (all from ~/Data/Lucerum/ICBM152, 1 mm, MNI 2009c grid):
  - brain = grey + white matter of Images/ICBM152seg.nii (labels 7 and 6), holes filled
  - the two cerebral hemispheres as continuous surfaces of that brain, each vertex painted with its nearest AAL
    cortical area (Atlas/AAL/ICBM152_AAL.nii); vertices more than PAINT_MM from any cortical area stay tissue
  - deep pieces: each subcortical AAL area as its own solid; each thalamus (its nuclei) and each substantia nigra
    (pars compacta + reticulata) moves as one piece, painted by its areas
  - the cerebellum as one piece painted by its AAL areas; the brainstem as the brain left below the cerebrum
Shading fields baked per vertex: sulcal depth (distance inside the brain's closed hull) and openness (how much brain
surrounds the vertex within 7 mm). Explode offsets are laid out here: pieces move out from the deep anatomy's centre,
stepping 1 mm until clear of the pieces already placed; the hemispheres slide sideways until clear of them.

Groupings and texts are Carto's: the .atl (divisions, descriptions, RDoC), networks.json (networks),
data/ICBM152_AAL_area_classes.json (cortex / subcortical / cerebellum, copied from LucerumCarto). Nothing is defined here.

Run:  python3 build.py [--data ~/Data/Lucerum] [--up 1.5] [--out <file.html>]
"""
from __future__ import annotations

import argparse
import base64
import json
import pathlib
import sys
import time

import nibabel as nib
import numpy as np
from scipy import ndimage as nd

from surfacenets import surface_nets, taubin, normals, compact

HERE = pathlib.Path(__file__).resolve().parent
#  A copy of LucerumCarto's resources/atlas/ICBM152_AAL_area_classes.json: keep the two the same.
CLASSES = HERE / "data" / "ICBM152_AAL_area_classes.json"
#  A copy of LucerumCarto's resources/atlas/ICBM152_AAL_brodmann.json: each AAL3 area's Brodmann areas, as the clinical
#  team accepted them and as Carto shows them. The build stops when the copy and Carto's file differ.
TABLE = HERE / "data" / "ICBM152_AAL_brodmann.json"
CARTO_TABLE = HERE.parents[1] / "LucerumCarto" / "resources" / "atlas" / "ICBM152_AAL_brodmann.json"
#  The template: the ICBM 2009c grid (193 x 229 x 193, 1 mm), as Carto's coordinate audit found it; no file names it.
TEMPLATE = "ICBM152 2009c"
DEFAULT_OUT = HERE.parent / "brain_atlas.html"
PAINT_MM = 4.0
T1_ISO = 0.50
#  Muted, tissue-like hues that stay apart from their neighbours and keep the folds readable.
PALETTE = ["#7C9A6B", "#6B85B5", "#A3779C", "#C9A66B", "#5FA39A", "#B5735E", "#8A7FBF", "#9BB06A", "#C48A9E",
           "#5E8FA8", "#B89A5E", "#7AA38A", "#A88566", "#6F7FA8", "#B07A7A", "#8FA6B8", "#9C8BB0", "#A9B07A",
           "#D0B07C", "#6E9C9E"]
POS_SCALE = 20          # positions shipped as int16 in 1/20 mm


def to_mni(ijk: np.ndarray) -> np.ndarray:
    """Voxel (i, j, k) -> MNI mm through the volumes' affine (x = 96 - i, y = j - 132, z = k - 78)."""
    return np.c_[96.0 - ijk[:, 0], ijk[:, 1] - 132.0, ijk[:, 2] - 78.0]


def b64(a: np.ndarray) -> str:
    return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode("ascii")


def orient(v: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Triangles wound so the closed surface's normals point out (positive signed volume)."""
    vol = np.einsum("ij,ij->i", v[t[:, 0]], np.cross(v[t[:, 1]], v[t[:, 2]])).sum()
    return t if vol > 0 else t[:, ::-1].copy()


def mesh_of(mask: np.ndarray, up: float, sigma: float = 0.7, smooth: int = 6, clamp: float = 0.6, pad: int = 3,
            value: np.ndarray | None = None, iso: float = 0.5):
    """Smooth closed surface of a mask, in MNI mm; with value, the iso-surface of value inside the mask instead."""
    idx = np.argwhere(mask)
    lo = np.maximum(idx.min(0) - pad, 0)
    hi = np.minimum(idx.max(0) + pad + 1, mask.shape)
    sub = mask[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].astype(np.float32)
    if value is not None:
        sub = sub * value[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    field = nd.gaussian_filter(sub, sigma)
    if up != 1:
        field = nd.zoom(field, up, order=1)
    if value is None:                              # a tiny nucleus blurs below 0.5: cut it at half its peak instead
        iso = min(iso, 0.5 * float(field.max()))
    v, t = surface_nets(field, iso)
    v = v / up + lo
    v = to_mni(v)
    t = orient(v, t)
    v = taubin(v, t, steps=smooth, clamp=clamp)
    # keep the largest connected piece only (stray voxels make specks)
    v, t = largest_component(v, t)
    return v, t


def largest_component(v, t):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = np.vstack([t[:, [0, 1]], t[:, [1, 2]]])
    g = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(len(v), len(v)))
    n, lab = connected_components(g, directed=False)
    if n == 1:
        return v, t
    keep = np.bincount(lab[t[:, 0]]).argmax()
    return compact(v, t[lab[t[:, 0]] == keep])


def sample(vol: np.ndarray, mni: np.ndarray, order: int = 1) -> np.ndarray:
    ijk = np.c_[96.0 - mni[:, 0], mni[:, 1] + 132.0, mni[:, 2] + 78.0].T
    return nd.map_coordinates(vol, ijk, order=order, mode="nearest")


def build(data: pathlib.Path, up: float, deep_up: float = 2.0) -> dict:
    t0 = time.time()
    root = data / "ICBM152"
    atl = json.loads((root / "Atlas/AAL/ICBM152_AAL.atl").read_text(encoding="utf-8"))
    nets = json.loads((root / "Atlas/AAL/networks.json").read_text(encoding="utf-8"))["groups"]
    cls = json.loads(CLASSES.read_text(encoding="utf-8"))["classes"]
    kind = {n: k for k, ns in cls.items() for n in ns}
    aal = np.asarray(nib.load(root / "Atlas/AAL/ICBM152_AAL.nii").dataobj).astype(np.int32)
    seg = np.asarray(nib.load(root / "Images/ICBM152seg.nii").dataobj)

    areas = atl["areas"]
    code_to_area = {a["code"]: i for i, a in enumerate(areas)}
    lut = np.full(aal.max() + 1, -1, np.int32)
    for c, i in code_to_area.items():
        lut[c] = i
    area_of = lut[aal]                                            # area index per voxel, -1 outside
    kind_arr = np.array([kind[a["name"]] for a in areas])
    side_arr = np.array([{"Left": "L", "Right": "R"}.get(a.get("hemisphere"), "M") for a in areas])

    brain = nd.binary_fill_holes((seg == 6) | (seg == 7) | (aal > 0))
    brain = nd.binary_opening(brain, iterations=1)
    lab = nd.label(brain)[0]
    brain = lab == np.bincount(lab.ravel())[1:].argmax() + 1

    def nearest(sel: np.ndarray):
        """Nearest area index (among sel areas) and its distance in mm, for every voxel."""
        m = (area_of >= 0) & sel[np.maximum(area_of, 0)]
        dist, ind = nd.distance_transform_edt(~m, return_indices=True)
        return area_of[tuple(ind)], dist

    is_cb = kind_arr == "cerebellum"
    is_cx = kind_arr == "cortex"
    is_deep = kind_arr == "subcortical"
    near_any, dist_any = nearest(np.ones(len(areas), bool))
    near_cb, dist_cb = nearest(is_cb)

    I, J, K = np.indices(brain.shape)
    X, Y, Z = 96.0 - I, J - 132.0, K - 78.0
    # cerebellum: brain voxels nearest a cerebellar area, behind and below the cerebrum
    cereb = brain & is_cb[near_any] & (Z < 5) & (Y < -25)
    cereb = nd.binary_fill_holes(nd.binary_closing(cereb, iterations=2)) & brain
    # brainstem: below the thalamus, in the midline column, not cerebellum, not cortex
    stem = brain & ~cereb & (Z < -8) & (np.abs(X) < 20) & (Y > -48) & (Y < -8) & (dist_any > 0) & ~is_cx[near_any]
    stem |= brain & np.isin(area_of, np.where([a["division"] == "Brainstem and Subcortical Nuclei" for a in areas])[0]) & (Z < -8)
    stem = nd.binary_opening(stem, iterations=1)
    l2 = nd.label(stem)[0]
    stem = l2 == np.bincount(l2.ravel())[1:].argmax() + 1
    cerebrum = brain & ~cereb & ~stem
    left = cerebrum & np.where(side_arr[near_any] == "M", X < 0, side_arr[near_any] == "L")
    right = cerebrum & ~left
    print(f"masks {time.time() - t0:.1f}s", file=sys.stderr)

    near_cx, dist_cx = nearest(is_cx)
    pieces = []

    #  The outer surface follows the T1 image: in the averaged template the segmentation closes the sulci, the T1's
    #  CSF dip keeps them. Each part takes the voxels nearest it within 3 mm of the brain.
    t1 = np.asarray(nib.load(root / "Images/ICBM152.nii").dataobj).astype(np.float32) / 255.0
    parts = np.zeros(brain.shape, np.int8)
    for k, m in enumerate((left, right, cereb, stem), 1):
        parts[m] = k
    zone = nd.binary_dilation(brain, iterations=3)
    pind = nd.distance_transform_edt(parts == 0, return_indices=True)[1]
    parts_full = np.where(zone, parts[tuple(pind)], 0)
    part_of = {"Left hemisphere": 1, "Right hemisphere": 2, "Cerebellum": 3, "Brainstem": 4}
    #  shading volumes, from the same T1 solid the surfaces are cut from, so the sulci count
    solid = nd.gaussian_filter(np.where(zone, t1, 0), 0.55) >= T1_ISO
    hull = nd.binary_closing(np.pad(solid, 12), structure=_ball(9))[12:-12, 12:-12, 12:-12]
    depth_vol = nd.distance_transform_edt(hull).astype(np.float32)
    ball = _ball(6).astype(np.float32)
    from scipy.signal import fftconvolve
    open_vol = fftconvolve(solid.astype(np.float32), ball / ball.sum(), mode="same").astype(np.float32)

    def painted(name, kind_, mask, near, dist, maxd, colourable):
        if name in part_of:
            v, t = mesh_of(parts_full == part_of[name], up, sigma=0.55, value=t1, iso=T1_ISO, smooth=4, clamp=0.5)
        else:                                      # the AAL solids step in 2 mm terraces: blur and smooth them away
            v, t = mesh_of(mask, deep_up, sigma=1.5, smooth=20, clamp=1.5)
        n = normals(v, t)
        # sample the label a little inside the surface, so a vertex takes the area it covers
        inner = v - n * 1.0
        reg = sample(near.astype(np.float32), inner, order=0).astype(np.int32)
        d = sample(dist.astype(np.float32), inner, order=1)
        reg[(d > maxd) | ~colourable[np.maximum(reg, 0)]] = -1
        reg = smooth_labels(reg, t, rounds=4)
        depth = sample(depth_vol, v)
        openness = sample(open_vol, v)
        # fold: 0 on crowns, 1 deep in a sulcus
        fold = np.clip(0.55 * _smooth(depth, 0.3, 4.0) + 0.6 * _smooth(openness, 0.45, 0.75), 0, 1)
        if kind_ in ("deep", "nucleus"):           # inside the brain: the brain's folds mean nothing here
            fold = np.full(len(v), 0.1)
        regions = sorted(int(r) for r in np.unique(reg) if r >= 0)
        pieces.append({"name": name, "kind": kind_, "v": v, "t": t, "n": n, "fold": fold, "reg": reg,
                       "mask": mask, "regions": regions})
        print(f"  {name}: {len(v)} vertices, {len(t)} triangles, {len(regions)} areas  {time.time() - t0:.1f}s",
              file=sys.stderr)

    painted("Left hemisphere", "hemi", left, near_cx, dist_cx, PAINT_MM, is_cx)
    painted("Right hemisphere", "hemi", right, near_cx, dist_cx, PAINT_MM, is_cx)
    painted("Cerebellum", "cerebellum", cereb, near_cb, dist_cb, 6.0, is_cb)
    painted("Brainstem", "brainstem", stem, near_any, dist_any, 0.0, np.zeros(len(areas), bool))

    # deep pieces: units move whole
    def unit_of(a):
        nm = a["name"]
        s = side_arr[code_to_area[a["code"]]]
        if nm.startswith("Thal_"):
            return f"Thalamus-{s}"
        if nm.startswith("SN_"):
            return f"Substantia nigra-{s}"
        return nm
    units: dict[str, list[int]] = {}
    for i, a in enumerate(areas):
        if is_deep[i] and a["division"] != "Brainstem and Subcortical Nuclei":
            units.setdefault(unit_of(a), []).append(i)
    near_deep, dist_deep = nearest(is_deep)
    for uname, members in units.items():
        m = np.isin(area_of, members)
        if m.sum() < 8:
            continue
        sel = np.zeros(len(areas), bool)
        sel[members] = True
        painted(uname, "deep", m, near_deep, dist_deep, 3.0, sel)
    # brainstem nuclei: small, kept as their own pieces inside the brainstem
    for i, a in enumerate(areas):
        if a["division"] == "Brainstem and Subcortical Nuclei":
            m = area_of == i
            if m.sum() >= 4:
                sel = np.zeros(len(areas), bool)
                sel[i] = True
                painted(a["name"], "nucleus", m, near_deep, dist_deep, 3.0, sel)

    layout_explode(pieces)
    print(f"layout {time.time() - t0:.1f}s", file=sys.stderr)

    region_colours = distinct_colours(areas, pieces)
    known = {a["name"] for a in areas}
    networks = [{"id": g["uniqueId"], "name": g["name"], "abbr": g.get("abbreviation", g["uniqueId"]),
                 "tag": g.get("tag", ""), "text": g.get("description", "").strip(),
                 "functions": [f.strip() for f in g.get("function", "").split(",") if f.strip()],
                 "subdomains": g.get("subdomains", []), "areas": [n for n in g["areas"] if n in known]}
                for g in nets]
    out_areas = []
    for i, a in enumerate(areas):
        sub = next((tg["values"] for tg in a.get("tags", []) if tg["name"] == "RDoC SubDomains"), [])
        m = area_of == i
        c = to_mni(np.argwhere(m).mean(0)[None])[0] if m.any() else [0, 0, 0]
        out_areas.append({"name": a["name"], "short": a.get("visiblename", a["name"]),
                          "anatomy": a.get("anatomicalDescription", ""), "text": a.get("description", ""),
                          "side": side_arr[i], "division": a.get("division", ""), "kind": kind_arr[i],
                          "atlasColor": a.get("color", "#888888"), "color": region_colours[i], "subdomains": sub,
                          "volume": int(m.sum()), "centre": [round(float(x), 1) for x in c]})
    out_pieces = []
    for p in pieces:
        v = p["v"]
        wide = len(v) >= 65536
        out_pieces.append({
            "side": side_of(p["name"]), "nv": len(v), "nt": len(p["t"]),
            "name": p["name"], "kind": p["kind"], "reg": b64((p["reg"] + 1).astype("u1")), "offset": [round(float(x), 2) for x in p["offset"]],
            "centre": [round(float(x), 2) for x in p["centre"]], "regions": p["regions"],
            "pos": b64(np.round(v * POS_SCALE).astype("<i2")), "nrm": b64(np.round(p["n"] * 127).astype("i1")),
            "fold": b64(np.round(p["fold"] * 255).astype("u1")), "wide": wide,
            "idx": b64(p["t"].astype("<u4" if wide else "<u2")),
        })
    print(f"done {time.time() - t0:.1f}s", file=sys.stderr)
    return {"atlas": atl.get("name", "AAL"), "posScale": POS_SCALE, "areas": out_areas, "networks": networks,
            "divisions": list(dict.fromkeys(a["division"] for a in out_areas)), "pieces": out_pieces}


def side_of(name: str) -> str:
    if name.startswith("Left") or name.endswith("-L"):
        return "L"
    if name.startswith("Right") or name.endswith("-R"):
        return "R"
    return ""


def report_brain(payload: dict) -> dict:
    """The brain the Live HTML report draws: per piece its kind, side, explode offset and centre, and one zlib blob of every
    piece's arrays one after the other (positions int16 in 1/posScale mm, fold u8, area u8 = index in `areas` + 1, then
    the triangles u2 or u4, each array starting on a 4-byte boundary). zlib, not gzip: Carto reads the positions too (qUncompress),
    to compute a stimulation field on the points the page draws. No patient data."""
    import zlib
    blob, pieces = bytearray(), []
    for p in payload["pieces"]:
        parts = [base64.b64decode(p[k]) for k in ("pos", "fold", "reg", "idx")]
        for b in parts:
            blob += b
            blob += bytes(-len(blob) % 4)
        piece = {k: p[k] for k in ("name", "kind", "side", "offset", "nv", "nt", "wide")}
        piece["middle"] = p["centre"]          # not "centre": the page payload's guard keeps that word for decision fields
        pieces.append(piece)
    return {"version": 1, "posScale": payload["posScale"], "areas": [a["name"] for a in payload["areas"]], "pieces": pieces,
            "data": base64.b64encode(zlib.compress(bytes(blob), 9)).decode("ascii")}


def smooth_labels(reg: np.ndarray, t: np.ndarray, rounds: int) -> np.ndarray:
    """Each vertex takes the commonest label among itself and its neighbours, a few times: area borders follow the
    surface instead of the voxel steps they were sampled from."""
    from scipy.sparse import coo_matrix, identity
    n = len(reg)
    e = np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    adj = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), shape=(n, n)).tocsr()
    adj.data[:] = 1
    adj = adj + identity(n, format="csr") * 1.5
    lab = reg + 1
    L = lab.max() + 1
    for _ in range(rounds):
        onehot = coo_matrix((np.ones(n), (np.arange(n), lab)), shape=(n, L)).tocsr()
        lab = np.asarray((adj @ onehot).argmax(axis=1)).ravel()
    return lab - 1


def _ball(r: int) -> np.ndarray:
    g = np.mgrid[-r:r + 1, -r:r + 1, -r:r + 1]
    return (g ** 2).sum(0) <= r * r


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def layout_explode(pieces: list[dict]) -> None:
    """Each piece's offset at full explode, in MNI mm. Deep pieces, cerebellum and brainstem step out from the deep
    anatomy's centre along their own direction, 1 mm at a time, until they (dilated 2 mm) touch no piece already
    placed; mirror pieces move by the same distance. The hemispheres then slide along x until 3 mm clear."""
    for p in pieces:
        idx = np.argwhere(p["mask"])
        p["vox"] = idx
        p["centre"] = to_mni(idx.mean(0)[None])[0]
        p["offset"] = np.zeros(3)
    inner = [p for p in pieces if p["kind"] != "hemi"]
    deep_box = np.array([p["centre"] for p in inner if p["kind"] in ("deep", "nucleus")])
    C = (deep_box.min(0) + deep_box.max(0)) / 2
    shape = pieces[0]["mask"].shape
    PAD = 90
    occ = np.zeros(tuple(s + 2 * PAD for s in shape), bool)
    dil = _ball(2)

    def vox_shift(mm):   # MNI mm offset -> voxel offset
        return np.round(np.array([-mm[0], mm[1], mm[2]])).astype(int)

    def footprint(p, mm):
        return p["vox"] + vox_shift(mm) + PAD

    def clear(p, mm):
        f = footprint(p, mm)
        if (f < 0).any() or (f >= np.array(occ.shape)).any():
            return True
        return not occ[tuple(f.T)].any()

    def place(p):
        f = footprint(p, p["offset"])
        m = np.zeros(occ.shape, bool)
        m[tuple(f.T)] = True
        occ[nd.binary_dilation(m, structure=dil, iterations=1)] = True

    def side(p):
        return p["name"][-2:] if p["name"][-2:] in ("-L", "-R") else ""

    inner.sort(key=lambda p: np.linalg.norm(p["centre"] - C))
    done = set()
    for p in inner:
        if id(p) in done:
            continue
        mates = [p]
        if side(p):
            twin = p["name"][:-2] + ("-R" if side(p) == "-L" else "-L")
            mates += [q for q in inner if q["name"] == twin and id(q) not in done]
        dist = []
        for q in mates:
            r = q["centre"] - C
            d = np.linalg.norm(r)
            u = r / d if d > 1e-3 else np.array([0, 0, -1.0])
            q["_u"] = u
            s = 0.6 * d
            while s < 0.6 * d + 60 and not (clear(q, u * s) and clear(q, u * max(s - 2, 0))):
                s += 1
            dist.append(s)
        s = max(dist)
        for q in mates:
            q["offset"] = q["_u"] * s
            place(q)
            done.add(id(q))
    for p in pieces:
        if p["kind"] != "hemi":
            continue
        sgn = -1 if p["name"].startswith("Left") else 1
        s = 0
        while s < 120 and not clear(p, np.array([sgn * s, 0, 0])):
            s += 1
        p["offset"] = np.array([sgn * (s + 3), 0.0, 0.0])
    for p in pieces:
        p.pop("vox", None)
        p.pop("_u", None)


def distinct_colours(areas: list[dict], pieces: list[dict]) -> list[str]:
    """A colour per area: hues spread around the circle, neighbours on the surface kept apart (greedy). Muted, as
    tissue, so the folds still read."""
    n = len(areas)
    adj = [set() for _ in range(n)]
    for p in pieces:
        tr = p["reg"][p["t"]]
        for a, b in ((0, 1), (1, 2), (2, 0)):
            x, y = tr[:, a], tr[:, b]
            m = (x != y) & (x >= 0) & (y >= 0)
            for u, v in set(zip(x[m].tolist(), y[m].tolist())):
                adj[u].add(v)
                adj[v].add(u)
    palette = [tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)) for h in PALETTE]
    chosen: list[int | None] = [None] * n
    count = [0] * len(palette)
    order = sorted(range(n), key=lambda i: -len(adj[i]))
    for i in order:
        # mirror areas share a colour, so left and right read as the same area
        nm = areas[i]["name"]
        twin = nm[:-2] + ("-R" if nm.endswith("-L") else "-L") if nm[-2:] in ("-L", "-R") else None
        tj = next((j for j, a in enumerate(areas) if a["name"] == twin), None)
        if tj is not None and chosen[tj] is not None:
            chosen[i] = chosen[tj]
            continue
        used = {chosen[j] for j in adj[i] | (adj[tj] if tj is not None else set()) if chosen[j] is not None}
        used_cols = [np.array(palette[u]) for u in used]
        def score(k):
            c = np.array(palette[k])
            near = min((np.abs(c - u).sum() for u in used_cols), default=3.0)
            return (k not in used, near - 0.06 * count[k])
        best = max(range(len(palette)), key=score)
        chosen[i] = best
        count[best] += 1
    return ["#%02x%02x%02x" % tuple(int(c * 255) for c in palette[k]) for k in chosen]


VENDOR = HERE / "vendor"
#  Carto's own font and logo, copied from LucerumCarto's assets/fonts/Poppins and assets/logos.
FONTS = HERE / "assets" / "fonts"
POPPINS = ((400, "Regular"), (500, "Medium"), (600, "SemiBold"), (700, "Bold"))
CARTO_LOGO = HERE / "assets" / "logos" / "Lucerum Carto Light Mode.svg"
CARTO_ICON = HERE / "assets" / "logos" / "Carto Icon.svg"
CARTO_LOGO_DARK = HERE / "assets" / "logos" / "Lucerum Carto Dark Mode.svg"
#  The page's imports, each written into the import map as a data: URL, so the page needs no network.
LIBRARIES = {"three": "three.module.min.js", "three/addons/controls/OrbitControls.js": "OrbitControls.js",
             "three/addons/environments/RoomEnvironment.js": "RoomEnvironment.js", "three-mesh-bvh": "three-mesh-bvh.module.js"}


#  The pieces' arrays as the page reads them: base64 text compresses badly, so the page gets one binary block.
#  Positions and triangle indices are stored as differences from the one before (neighbours on a surface are close,
#  so the differences are small), and every multi-byte array byte-plane by byte-plane (all low bytes, then all high
#  bytes), which gzip packs far better. Normals, fold and area stay as they are. About 12.3 MB of page becomes 5.4.
ARRAYS = (("pos", np.int16), ("nrm", np.int8), ("fold", np.uint8), ("reg", np.uint8))


def pack(payload: dict) -> bytes:
    def planes(a: np.ndarray) -> bytes:
        return a.view(np.uint8).reshape(-1, a.itemsize).T.tobytes() if a.itemsize > 1 else a.tobytes()
    head, chunks, at = dict(payload), [], 0
    head["pieces"] = []
    for P in payload["pieces"]:
        Q = {k: v for k, v in P.items() if k not in ("pos", "nrm", "fold", "reg", "idx")}
        Q["bin"] = {}
        arrays = {k: np.frombuffer(base64.b64decode(P[k]), t) for k, t in ARRAYS}
        p3 = arrays["pos"].reshape(-1, 3).astype(np.int32)
        arrays["pos"] = np.diff(p3, axis=0, prepend=0).astype(np.int16)
        assert np.array_equal(np.cumsum(arrays["pos"].reshape(-1, 3).astype(np.int32), axis=0), p3)
        idx = np.frombuffer(base64.b64decode(P["idx"]), np.uint32 if P["wide"] else np.uint16).astype(np.int64)
        arrays["idx"] = np.diff(idx, prepend=0).astype(np.int32)
        for k, a in arrays.items():
            b = planes(a); chunks.append(b); Q["bin"][k] = [at, a.size]; at += len(b)
        head["pieces"].append(Q)
    h = json.dumps(head, separators=(",", ":")).encode("utf-8")
    return len(h).to_bytes(4, "little") + h + b"".join(chunks)


#  The characters the page writes: Latin with accents, punctuation, arrows and the few symbols in template.html.
#  Anything else falls back to the system font, as any glyph Poppins lacks already does.
FONT_TEXT = "U+0020-007E,U+00A0-00FF,U+0152-0153,U+2010-2027,U+2039-203A,U+2190-21FF,U+2500,U+25B6,U+25BE,U+2713,U+2715,U+27F2,U+2922"


def subset_font(path: pathlib.Path) -> bytes:
    """Poppins cut to FONT_TEXT and packed as WOFF: about a fifth of the full TTF."""
    import io
    from fontTools import subset
    from fontTools.ttLib import TTFont
    font = TTFont(path, recalcTimestamp=False)   # no time stamp: the same source gives the same page
    opts = subset.Options(); opts.flavor = "woff"; opts.layout_features = ["*"]
    sub = subset.Subsetter(opts); sub.populate(unicodes=subset.parse_unicodes(FONT_TEXT)); sub.subset(font)
    out = io.BytesIO(); font.flavor = "woff"; font.save(out, reorderTables=False)
    return out.getvalue()


def inline_libraries(page: str) -> str:
    imports = {name: "data:text/javascript;base64," + base64.b64encode((VENDOR / f).read_bytes()).decode("ascii")
               for name, f in LIBRARIES.items()}
    notices = "\n\n".join((VENDOR / f).read_text(encoding="utf-8").replace("--", "- -")
                           for f in ("LICENSE-three.txt", "LICENSE-three-mesh-bvh.txt"))
    notices += "\n\n" + (FONTS / "OFL.txt").read_text(encoding="utf-8").replace("--", "- -")
    page = page.replace("<!--__LICENCES__-->", "<!--\nThis page includes three.js 0.170.0, three-mesh-bvh 0.8.3 and the Poppins font:\n\n"
                        + notices + "\n-->")
    faces = "\n".join("@font-face { font-family: \"Poppins\"; font-weight: %d; font-style: normal; font-display: block; "
                      "src: url(data:font/woff;base64,%s) format(\"woff\"); }"
                      % (w, base64.b64encode(subset_font(FONTS / f"Poppins-{n}.ttf")).decode("ascii"))
                      for w, n in POPPINS)
    page = page.replace("/*__FONTS__*/", faces)
    page = page.replace("__CARTO_LOGO__", "data:image/svg+xml;base64," + base64.b64encode(CARTO_LOGO.read_bytes()).decode("ascii"))
    page = page.replace("__CARTO_LOGO_DARK__", "data:image/svg+xml;base64," + base64.b64encode(CARTO_LOGO_DARK.read_bytes()).decode("ascii"))
    page = page.replace("__CARTO_ICON__", "data:image/svg+xml;base64," + base64.b64encode(CARTO_ICON.read_bytes()).decode("ascii"))
    return page.replace("__IMPORTMAP__", json.dumps({"imports": imports}))


def sources(data: pathlib.Path, payload: dict) -> None:
    """The template and atlas names, and each area's Brodmann areas by the Brodmann atlas's visible names, from the
    table Carto reads (resources/atlas/ICBM152_AAL_brodmann.json)."""
    if CARTO_TABLE.exists() and CARTO_TABLE.read_bytes() != TABLE.read_bytes():
        sys.exit(f"{TABLE} differs from Carto's {CARTO_TABLE}: copy it again")
    regions = json.loads(TABLE.read_text(encoding="utf-8"))["areas"]
    ba = json.loads((data / "ICBM152/Atlas/BA/ICBM152_BA.atl").read_text(encoding="utf-8"))["areas"]
    visible = {a["name"]: a.get("visiblename", a["name"]) for a in ba}

    def ba_name(key: str) -> str:
        return visible.get(key, key)   # Brodmann 31 and 33 have no area in Carto's Brodmann atlas: their key

    missing = [a["name"] for a in payload["areas"] if a["name"] not in regions]
    if missing:
        sys.exit(f"areas missing from the table: {missing}")
    for a in payload["areas"]:
        a["brodmann"] = [ba_name(t) for t in regions[a["name"]]]
    payload["template"] = TEMPLATE
    payload["atlasName"] = "AAL3"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=pathlib.Path, default=pathlib.Path.home() / "Data/Lucerum")
    ap.add_argument("--up", type=float, default=1.0, help="surface resolution: 1 = 1 mm (about Planum's vertex count), 1.5 = 0.67 mm")
    ap.add_argument("--out", type=pathlib.Path, default=DEFAULT_OUT)
    ap.add_argument("--deep-up", type=float, default=2.0, help="resolution of the deep pieces (they are blurred, so 1 is enough for the report)")
    ap.add_argument("--report", type=pathlib.Path, help="write only the report's brain (JSON) here, no page")
    ap.add_argument("--page-only", action="store_true", help="reuse the last anatomy, rewrite only the page")
    args = ap.parse_args()
    if args.report and args.page_only:
        ap.error("--report builds the anatomy in full; it cannot be used with --page-only")
    cache = args.out.with_suffix(".payload.json")
    if args.page_only and cache.exists():
        payload = json.loads(cache.read_text(encoding="utf-8"))
    else:
        payload = build(args.data, args.up, args.deep_up)
        if args.report:
            args.report.write_text(json.dumps(report_brain(payload), separators=(",", ":")), encoding="utf-8")
            print(f"{args.report}  {args.report.stat().st_size / 1e6:.2f} MB")
            return
        cache.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    sources(args.data, payload)
    page = (HERE / "template.html").read_text(encoding="utf-8")
    import gzip
    blob = gzip.compress(pack(payload), 9, mtime=0)   # no time stamp: the same source gives the same page
    page = page.replace("__DATA_GZ__", base64.b64encode(blob).decode("ascii"))
    page = inline_libraries(page)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")
    print(f"{args.out}  {args.out.stat().st_size / 1e6:.1f} MB  {len(payload['pieces'])} pieces")
    #  Carto ships the page with its data, not in the program: <data>/ICBM152/BrainAtlas/brain_atlas.html, found through
    #  the data folder Carto reads everything else from. Written only where that template's data is.
    if (args.data / "ICBM152").is_dir():
        shipped = args.data / "ICBM152" / "BrainAtlas" / "brain_atlas.html"
        shipped.parent.mkdir(exist_ok=True)
        shipped.write_text(page, encoding="utf-8")
        print(f"{shipped}  (Carto's data copy)")


if __name__ == "__main__":
    main()
