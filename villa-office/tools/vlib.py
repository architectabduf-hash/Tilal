"""Geometry core: one model -> plans, elevations, sections, shadows and 3D.

Units: metres. Plan axes +x right, +y up. z=0 is finished plot level.
Rooms are drawn to WALL CENTRELINES, so neighbouring rooms share an edge.
"""
import hashlib, json, math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from shapely import affinity
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union

PARTS = ["site", "plan", "structure", "landscape", "facade"]
SLAB = 0.35
MITRE = dict(join_style="mitre", mitre_limit=5)
# side: (outward normal, function giving the horizontal drawing coordinate)
SIDES = {
    "bottom": ((0, -1), lambda x, y: x),
    "right": ((1, 0), lambda x, y: y),
    "top": ((0, 1), lambda x, y: -x),
    "left": ((-1, 0), lambda x, y: -y),
}
COMPASS_AR = ["الشمالية", "الشمالية الشرقية", "الشرقية", "الجنوبية الشرقية",
              "الجنوبية", "الجنوبية الغربية", "الغربية", "الشمالية الغربية"]
DEFAULT_MATS = {
    "wall": "#ece6da", "glass": "#7f9aa3", "frame": "#3a3835", "wood": "#9a6b43",
    "slab": "#d9d4c9", "plinth": "#b9b1a3", "metal": "#4a4845", "stone": "#c9b596",
    "guard": "#bcd0d4", "paving": "#d8cfbf", "lawn": "#8fa56b", "bed": "#7c8b5a",
    "water": "#4fa6b5", "pool": "#8fcbd2", "boundary": "#ded6c7", "ground": "#cbbd9f",
    "road": "#77777a", "column": "#d9d4c9", "frosted": "#dde6e6",
}


def load(project):
    d = Path(project) / "model"
    m = {}
    for p in PARTS:
        f = d / f"{p}.json"
        m[p] = json.loads(f.read_text("utf-8")) if f.exists() else {}
    m["dir"] = Path(project)
    return m


def model_hash(m):
    """Fingerprint of everything that changes the building. Cameras and cover excluded."""
    core = {p: m[p] for p in PARTS}
    core["facade"] = {k: v for k, v in m["facade"].items() if k != "cameras"}
    return hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:12]


def shape(o):
    if "rect" in o:
        x, y, w, h = o["rect"]
        # rounded so that 8.6 + 2.8 meets 11.4 exactly; hairline gaps would become walls
        return box(round(x, 3), round(y, 3), round(x + w, 3), round(y + h, 3))
    return Polygon([(round(x, 3), round(y, 3)) for x, y in o["poly"]])


def polys(g):
    """Flatten any geometry to its non-trivial polygons."""
    if g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g] if g.area > 1e-5 else []
    return [q for p in getattr(g, "geoms", []) for q in polys(p)]


def plot(m):
    return Polygon(m["site"]["plot"])


def thick(m):
    w = m["plan"].get("wall", {})
    return w.get("ext", 0.25), w.get("int", 0.2)


def floors(m):
    return m["plan"].get("floors", [])


def rooms(f, outdoor=False):
    return [r for r in f["rooms"] if bool(r.get("outdoor")) == outdoor]


def indoor(f):
    return unary_union([shape(r) for r in rooms(f)]) if rooms(f) else Polygon()


def outer(m, f):
    """Enclosed outline to the outside wall face."""
    return indoor(f).buffer(thick(m)[0] / 2, **MITRE)


def net(m, f, r):
    """Clear polygon of a room between wall faces."""
    te, ti = thick(m)
    p = shape(r)
    if r.get("outdoor"):
        return p.difference(outer(m, f))
    return p.buffer(-ti / 2, **MITRE).intersection(indoor(f).buffer(-te / 2, **MITRE))


def voids(f):
    return unary_union([shape(r) for r in f["rooms"] if r["type"] == "void"]) \
        if any(r["type"] == "void" for r in f["rooms"]) else Polygon()


def spiral(r):
    """Spiral/helical stair parameters: centre, outer and inner radius, start angle, sweep."""
    x0, y0, x1, y1 = shape(r).bounds
    s = r.get("spiral", {})
    cx, cy = s.get("c", [(x0 + x1) / 2, (y0 + y1) / 2])
    return cx, cy, s.get("d", min(x1 - x0, y1 - y0) - 0.25) / 2, s.get("inner", 0.1), s.get("start", 0), s.get("sweep", 360)


def risers(h):
    return max(4, math.ceil(h / 0.175))


def wedge(cx, cy, r0, r1, a0, a1):
    n = max(2, int(abs(a1 - a0) / 6) + 1)
    A = [math.radians(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
    return Polygon([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)) for a in A] +
                   [(cx + r0 * math.cos(a), cy + r0 * math.sin(a)) for a in reversed(A)]).buffer(0)


def stair_hole(m, f):
    """Opening a floor's slab needs over the stair below."""
    out = []
    for r in rooms(f):
        if r["type"] == "stair":
            if "landing" in r:  # the whole cell is open except the arrival landing
                out.append(net(m, f, r).difference(Polygon(r["landing"]["poly"])))
            elif r.get("stair") == "spiral":
                cx, cy, R, *_ = spiral(r)
                out.append(Point(cx, cy).buffer(R, 24).intersection(net(m, f, r)))
            else:
                out.append(net(m, f, r))
    return unary_union(out) if out else Polygon()


def canopy(t, sp):
    return t.get("canopy", sp["canopy"])


def high_z(m):
    """Highest built point over the house: parapet or any solid standing above it."""
    o = outer(m, floors(m)[-1])
    return max([top_z(m)] + [s["z1"] for s in solids(m) if s["poly"].intersection(o).area > .02])


def focus(m, pad=16):
    """Window around the house used for zoomed drawings on large plots."""
    P = plot(m).bounds
    if not floors(m) or max(P[2] - P[0], P[3] - P[1]) < 60:
        return P
    if "focus" in m["landscape"]:
        x, y, w, h = m["landscape"]["focus"]
        return x, y, x + w, y + h
    b = unary_union([outer(m, f) for f in floors(m)]).buffer(pad).bounds
    return max(P[0], b[0]), max(P[1], b[1]), min(P[2], b[2]), min(P[3], b[3])


def walls(m, f):
    te, ti = thick(m)
    ind = indoor(f)
    ext = ind.buffer(te / 2, **MITRE).difference(ind.buffer(-te / 2, **MITRE))
    lines = unary_union([shape(r).exterior for r in rooms(f)])
    inn = lines.buffer(ti / 2, cap_style="square", join_style="mitre")
    return ext, inn.intersection(ind).difference(ext)


def is_exterior(f, o):
    return indoor(f).boundary.distance(LineString([o["a"], o["b"]]).centroid) < 0.05


def op_shape(m, f, o, extra=0.03):
    te, ti = thick(m)
    t = te if is_exterior(f, o) else ti
    return LineString([o["a"], o["b"]]).buffer(t / 2 + extra, cap_style="flat")


def op_z(f, o):
    k = o["kind"]
    sill = o.get("sill", 0.9 if k == "window" else 0.0)
    head = o.get("head", f["h"] - SLAB if k == "open" else 2.4)
    return f["z"] + sill, f["z"] + head


def op_rooms(m, f, o):
    """Room ids on both sides of an opening (None = outside)."""
    (ax, ay), (bx, by) = o["a"], o["b"]
    L = math.dist(o["a"], o["b"]) or 1
    nx, ny = -(by - ay) / L, (bx - ax) / L
    out = []
    for s in (1, -1):
        p = Point((ax + bx) / 2 + s * nx * 0.4, (ay + by) / 2 + s * ny * 0.4)
        out.append(next((r["id"] for r in f["rooms"] if shape(r).contains(p)), None))
    return out


def top_z(m):
    f = floors(m)[-1]
    return f["z"] + f["h"] + m["facade"].get("parapet", 1.0)


def columns(m, fid=None):
    c = m["structure"].get("columns", [])
    return [x for x in c if fid is None or fid in x["floors"]]


def col_shape(c):
    w, d = c.get("w", 0.3), c.get("d", 0.3)
    return box(c["x"] - w / 2, c["y"] - d / 2, c["x"] + w / 2, c["y"] + d / 2)


# ------------------------------------------------------------------ solids
def solids(m):
    """Every building element as a vertical prism. Elevations, sections, shadow
    studies and the Blender scene all read this list, so they cannot disagree."""
    out = []

    def add(g, z0, z1, mat, tag):
        if z1 - z0 > 1e-4:
            out.extend(dict(poly=p, z0=z0, z1=z1, mat=mat, tag=tag) for p in polys(g))

    te, ti = thick(m)
    fc = m["facade"]
    base = fc.get("wall_material", "wall")
    par = fc.get("parapet", 1.0)
    fl = floors(m)
    for i, f in enumerate(fl):
        z, top = f["z"], f["z"] + f["h"]
        o = outer(m, f)
        up = outer(m, fl[i + 1]) if i + 1 < len(fl) else Polygon()
        upt = unary_union([shape(r) for r in rooms(fl[i + 1], True)]) if i + 1 < len(fl) else Polygon()
        if i == 0:
            add(o, 0, z, "plinth", "plinth")
        else:
            add(o.buffer(-0.02, **MITRE).difference(voids(f)).difference(stair_hole(m, f)), z - SLAB, z, "slab", "slab")
        ext, inn = walls(m, f)
        ops = f.get("openings", [])
        cut = unary_union([op_shape(m, f, q) for q in ops]) if ops else Polygon()

        def ext_pieces(g):
            rest = g
            for zn in fc.get("zones", []):
                if zn["floor"] == f["id"]:
                    hit = rest.intersection(shape(zn))
                    if not hit.is_empty:
                        yield hit, zn["mat"]
                    rest = rest.difference(shape(zn))
            yield rest, base

        for g, mat in ext_pieces(ext.difference(cut)):
            add(g, z, top, mat, "wall")
        add(inn.difference(cut), z, top - SLAB, base, "inner")
        for q in ops:
            z0, z1 = op_z(f, q)
            ex = is_exterior(f, q)
            g = op_shape(m, f, q).intersection(ext if ex else inn)
            for gg, mat in (ext_pieces(g) if ex else [(g, base)]):
                add(gg, z, z0, mat, "wall" if ex else "inner")
                add(gg, z1, top if ex else top - SLAB, mat, "wall" if ex else "inner")
            if q["kind"] == "open":
                continue
            line = LineString([q["a"], q["b"]])
            L = line.length
            if q["kind"] in ("door", "garage"):
                add(line.buffer(0.03, cap_style="flat"), z0, z1,
                    "frosted" if q.get("finish") == "frosted" else q.get("mat", "wood" if q["kind"] == "door" else "metal"), "door")
                continue
            if q.get("infill") == "louvre":
                for k in range(max(1, int((z1 - z0) / .12))):
                    add(line.buffer(0.04, cap_style="flat"), z0 + .12 * k + .03, z0 + .12 * k + .07, q.get("mat", "frame"), "frame")
            else:
                add(line.buffer(0.015, cap_style="flat"), z0, z1, "frosted" if q.get("finish") == "frosted" else "glass", "glass")
            n = max(1, round(L / q.get("panel", 1.5)))
            for k in range(n + 1):
                s = min(max(k * L / n, 0.03), L - 0.03)
                a, b = line.interpolate(s - 0.025), line.interpolate(s + 0.025)
                add(LineString([a, b]).buffer(0.04, cap_style="flat"), z0, z1, "frame", "frame")
            for zz in (z0, z1 - 0.05):
                add(line.buffer(0.04, cap_style="flat"), zz, zz + 0.05, "frame", "frame")
        for r in rooms(f):
            if "landing" in r:
                q = r["landing"]
                add(Polygon(q["poly"]).difference(voids(f)), z - q.get("t", SLAB), z, r.get("mat", "slab"), "inner")
                for ln in q.get("guard", {}).get("lines", []):
                    add(LineString(ln).buffer(.02, cap_style="flat"), z, z + q["guard"].get("h", 1.1), "guard", "guard")
            if r["type"] == "stair" and r.get("stair") == "spiral" and i + 1 < len(fl):
                cx, cy, R, r0, a0, sw = spiral(r)
                n = risers(f["h"])
                smat = r.get("mat", "slab")
                for k in range(n - 1):
                    a, b, zz = a0 + sw * k / (n - 1), a0 + sw * (k + 1) / (n - 1), z + f["h"] * (k + 1) / n
                    add(wedge(cx, cy, r0, R, a, b), zz - 0.2, zz, smat, "inner")
                    add(wedge(cx, cy, R - 0.03, R, a, b), zz, zz + 0.95, "guard", "guard")
                if r0 <= 0.2:
                    add(Point(cx, cy).buffer(r0), z, top + 1.0, smat, "inner")
        # terraces and balconies
        for r in rooms(f, True):
            g = shape(r).difference(o)
            add(g, 0 if i == 0 else z - SLAB, z - 0.02, r.get("mat", "paving" if i == 0 else "slab"), "terrace")
            if i > 0 and r.get("guard", True):
                edge = g.difference(g.buffer(-0.04, **MITRE)).difference(o.buffer(0.05, **MITRE))
                add(edge, z - 0.02, z + 1.1, "guard", "guard")
        # roof left uncovered by the floor above, with its parapet
        roof = o.difference(up)
        add(roof.intersection(o.buffer(-0.02, **MITRE)), top - SLAB, top, "slab", "roof")
        ring_src = o.difference(up.buffer(0.01, **MITRE)).difference(upt.buffer(0.01, **MITRE))
        ring = o.difference(o.buffer(-0.2, **MITRE)).intersection(ring_src)
        for g, mat in ext_pieces(ring):
            add(g, top, top + par, mat, "wall")
    for c in columns(m):
        for f in fl:
            if f["id"] in c["floors"]:
                exposed = col_shape(c).difference(outer(m, f)).area > 0.005
                # flush columns sit 1 cm inside the wall so faces never coincide
                add(col_shape(c) if exposed else col_shape(c).buffer(-0.01, **MITRE), 0 if f is fl[0] and exposed else f["z"], f["z"] + f["h"] - (0 if exposed else SLAB),
                    c.get("mat", "column"), "column" if exposed else "inner")
    for ft in fc.get("features", []):
        mat, k = ft.get("mat", "wood"), ft.get("kind", "box")
        if k == "box":
            add(shape(ft), ft["z0"], ft["z1"], mat, "feature")
        elif k == "louvres":
            ln = LineString([ft["a"], ft["b"]])
            w, d = ft.get("size", [0.06, 0.2])
            n = max(1, round(ln.length / ft.get("spacing", 0.2)))
            for j in range(n + 1):
                s = min(max(j * ln.length / n, w / 2), ln.length - w / 2)
                seg = LineString([ln.interpolate(s - w / 2), ln.interpolate(s + w / 2)])
                add(seg.buffer(d / 2, cap_style="flat"), ft["z0"], ft["z1"], mat, "feature")
        elif k == "pergola":
            x, y, w, h = ft["rect"]
            dz, sp = ft.get("depth", 0.2), ft.get("spacing", 0.4)
            along_x = ft.get("dir", "x") == "x"
            n = max(1, round((h if along_x else w) / sp))
            for j in range(n + 1):
                t = j * ((h if along_x else w) - 0.07) / n
                add(box(x, y + t, x + w, y + t + 0.07) if along_x else box(x + t, y, x + t + 0.07, y + h),
                    ft["z"], ft["z"] + dz, mat, "feature")
    return out


def site_solids(m):
    """Ground surfaces, pool and boundary wall as prisms (3D scene and shadows)."""
    ls, P = m["landscape"], plot(m)
    out = []

    def add(g, z0, z1, mat, tag):
        out.extend(dict(poly=p, z0=z0, z1=z1, mat=mat, tag=tag) for p in polys(g))

    pools = [(w, shape(w)) for w in ls.get("water", [])]
    pu = unary_union([g for _, g in pools]) if pools else Polygon()
    bld = outer(m, floors(m)[0]) if floors(m) else Polygon()
    used = unary_union([pu, bld])
    add(P.difference(used), -0.4, 0.0, "ground", "ground")
    for w, g in pools:
        dep = w.get("depth", 1.4)
        add(g, -dep - 0.1, -dep, "pool", "pool")
        add(g.difference(g.buffer(-0.05, **MITRE)), -dep, 0.02, "pool", "pool")
        add(g.buffer(-0.05, **MITRE), -dep, -0.08, "water", "water")
    for key, h in (("paving", 0.05), ("beds", 0.12), ("lawn", 0.04)):
        for s in ls.get(key, []):
            g = shape(s).intersection(P).difference(used)
            used = used.union(g)
            add(g, 0.0, h, s.get("mat", {"beds": "bed"}.get(key, key)), key)
    bw = ls.get("boundary", {})
    if bw.get("h"):
        ring = P.difference(P.buffer(-0.2, **MITRE))
        for gt in bw.get("gates", []):
            hole = LineString([gt["a"], gt["b"]]).buffer(0.35, cap_style="flat")
            leaf = ring.intersection(hole)
            ring = ring.difference(hole)
            add(leaf, 0.05, gt.get("h", bw["h"]), gt.get("mat", "metal"), "gate")
        add(ring, 0, bw["h"], bw.get("mat", "boundary"), "boundary")
    return out


# -------------------------------------------------------------------- sun
def sun(lat, lon, when):
    """NOAA solar position. `when` is timezone-aware. Returns (altitude, azimuth) deg."""
    u = when.astimezone(timezone.utc)
    jd = u.timestamp() / 86400 + 2440587.5
    t = (jd - 2451545) / 36525
    L0 = (280.46646 + t * (36000.76983 + t * 0.0003032)) % 360
    M = math.radians(357.52911 + t * (35999.05029 - 0.0001537 * t))
    e = 0.016708634 - t * 0.000042037
    C = (1.914602 - t * 0.004817) * math.sin(M) + 0.019993 * math.sin(2 * M) + 0.000289 * math.sin(3 * M)
    om = math.radians(125.04 - 1934.136 * t)
    lam = math.radians(L0 + C - 0.00569 - 0.00478 * math.sin(om))
    eps = math.radians(23.439291 - 0.0130042 * t + 0.00256 * math.cos(om))
    dec = math.asin(math.sin(eps) * math.sin(lam))
    y = math.tan(eps / 2) ** 2
    l0 = math.radians(L0)
    eot = 4 * math.degrees(y * math.sin(2 * l0) - 2 * e * math.sin(M) + 4 * e * y * math.sin(M) * math.cos(2 * l0)
                           - 0.5 * y * y * math.sin(4 * l0) - 1.25 * e * e * math.sin(2 * M))
    mins = u.hour * 60 + u.minute + u.second / 60
    ha = math.radians(((mins + eot + 4 * lon) % 1440) / 4 - 180)
    la = math.radians(lat)
    alt = math.asin(math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha))
    az = math.atan2(-math.sin(ha), math.tan(dec) * math.cos(la) - math.sin(la) * math.cos(ha))
    return math.degrees(alt), math.degrees(az) % 360


def local(m, month, day, hour, year=2026):
    tz = timezone(timedelta(hours=m["site"].get("tz", 4)))
    h = int(hour)
    return datetime(year, month, day, h, round((hour - h) * 60) % 60, tzinfo=tz)


def plan_dir(m, bearing):
    """Unit vector in plan axes for a compass bearing."""
    a = math.radians(bearing - m["site"].get("y_axis_bearing", 0))
    return math.sin(a), math.cos(a)


def compass(bearing):
    return COMPASS_AR[round((bearing % 360) / 45) % 8]


def side_name(m, side):
    b = {"top": 0, "right": 90, "bottom": 180, "left": 270}[side] + m["site"].get("y_axis_bearing", 0)
    return "الواجهة " + compass(b)


def shadow(m, alt, az, items=None):
    """Ground shadow polygon for a sun position (None below 3 degrees)."""
    if alt < 3:
        return None
    dx, dy = plan_dir(m, az)
    k = 1 / math.tan(math.radians(alt))
    parts = []
    for s in items if items is not None else solids(m):
        if s["tag"] in ("glass", "guard", "inner", "frame", "door"):
            continue
        if s["tag"] == "feature" and min(dims(s["poly"])) < .11:
            continue  # slats and railings: invisible at plan scale, slow by the hundred
        a = affinity.translate(s["poly"], -dx * k * max(s["z0"], 0), -dy * k * max(s["z0"], 0))
        b = affinity.translate(s["poly"], -dx * k * s["z1"], -dy * k * s["z1"])
        # sweep edge by edge so concave outlines keep their notches
        c = list(a.exterior.coords)
        d = list(b.exterior.coords)
        parts += [a, b] + [MultiPoint([c[i], c[i + 1], d[i], d[i + 1]]).convex_hull for i in range(len(c) - 1)]
    g = unary_union([p for p in parts if p.geom_type == "Polygon"])
    return g


# --------------------------------------------------------------- schedule
def areas(m):
    P = plot(m).area
    per = []
    for f in floors(m):
        o = outer(m, f)
        per.append(dict(id=f["id"], name=f["name"], gross=o.area - voids(f).area,
                        outdoor=sum(net(m, f, r).area for r in rooms(f, True)),
                        rooms=[dict(id=r["id"], name=r["name"], type=r["type"], outdoor=bool(r.get("outdoor")),
                                    area=net(m, f, r).area, dims=dims(net(m, f, r))) for r in f["rooms"]]))
    cov = unary_union([outer(m, f) for f in floors(m)]).area if floors(m) else 0
    g = sum(p["gross"] for p in per)
    bal = sum(p["outdoor"] for p in per[1:])
    return dict(plot=P, floors=per, gross=g, balconies=bal, total=g + bal, coverage=cov / P, far=g / P)


def dims(g):
    if g.is_empty:
        return [0, 0]
    x0, y0, x1, y1 = g.bounds
    return [x1 - x0, y1 - y0]
