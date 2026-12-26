"""Measured climate review per room: direct sun through the glass and the path of the good wind.

Sun: m2.h of sunlit glass projected to the sun (21 Dec, 21 Jul), shaded by the building's own
solids (overhangs, fins, reveals, wings) and neighbours; trees are not counted.
Wind: an opening is an inlet when it faces within 70 deg of the good wind and the house does not
block it within 8 m. Half of an opening counts as openable; `fixed: true` counts as zero.
"""
import math
from collections import deque
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree
import vlib

HAB = ("living", "dining", "majlis", "bedroom", "master", "office")
SKIP = ("glass", "guard", "inner", "frame", "door")
WINTER, SUMMER = (12, 21), (7, 21)


def good_wind(m):
    return next((w["from"] for w in m["site"].get("wind", []) if w.get("good")), None)


class Rays:
    def __init__(self, m):
        self.s = [s for s in vlib.solids(m) if s["tag"] not in SKIP]
        for n in m["site"].get("neighbours", []):
            self.s.append(dict(poly=vlib.shape(n), z0=0, z1=n["h"]))
        self.t = STRtree([s["poly"] for s in self.s])

    def hit(self, x, y, z, dx, dy, slope, far=60):
        ln = LineString([(x, y), (x + dx * far, y + dy * far)])
        for i in self.t.query(ln):
            s = self.s[i]
            g = ln.intersection(s["poly"])
            if g.is_empty or g.length < .01:
                continue
            b = [math.dist((x, y), p) for q in getattr(g, "geoms", [g]) for p in q.coords]
            za, zb = z + slope * min(b), z + slope * max(b)
            if za < s["z1"] - .001 and zb > s["z0"] + .001:
                return True
        return False


def analyse(m):
    R, wf = Rays(m), good_wind(m)
    lat, lon = m["site"]["lat"], m["site"]["lon"]
    suns = {}
    for key, (mo, d) in (("winter", WINTER), ("summer", SUMMER)):
        L = []
        for i in range(9, 40):
            alt, az = vlib.sun(lat, lon, vlib.local(m, mo, d, i / 2))
            if alt > 3:
                L.append((alt, *vlib.plan_dir(m, az)))
        suns[key] = L
    W = vlib.plan_dir(m, wf) if wf is not None else None
    out, info, links = [], {}, {}
    stairs = {}
    for f in vlib.floors(m):
        ind = vlib.indoor(f)
        for r in vlib.rooms(f):
            info[r["id"]] = dict(id=r["id"], name=r["name"], type=r["type"], floor=f["name"],
                                 winter=0., summer=0., inlet=0., outlet=0., glass=0.)
            links.setdefault(r["id"], [])
            if r["type"] == "stair":
                stairs.setdefault(tuple(round(v) for v in vlib.shape(r).centroid.coords[0]), []).append(r["id"])
        for o in f["openings"]:
            ids = [i if i in info else None for i in vlib.op_rooms(m, f, o)]
            if ids[0] and ids[1]:
                if o["kind"] != "window" and not o.get("fixed"):
                    c = 0 if o["kind"] in ("open", "slide") else 1
                    links[ids[0]].append((ids[1], c)); links[ids[1]].append((ids[0], c))
                continue
            rid = ids[0] or ids[1]
            if not rid:
                continue
            (ax, ay), (bx, by) = o["a"], o["b"]
            L = math.dist(o["a"], o["b"])
            nx, ny = -(by - ay) / L, (bx - ax) / L
            if ind.contains(Point((ax + bx) / 2 + nx * .3, (ay + by) / 2 + ny * .3)):
                nx, ny = -nx, -ny
            z0, z1 = vlib.op_z(f, o)
            A = L * (z1 - z0)
            pts = [(ax + (bx - ax) * u, ay + (by - ay) * u, z0 + (z1 - z0) * v) for u in (.15, .5, .85) for v in (.15, .5, .85)]
            q = info[rid]
            opaque = o["kind"] in ("door", "garage") and o.get("mat") != "glass"
            if not opaque:
                q["glass"] += A
                for key in suns:
                    for alt, dx, dy in suns[key]:
                        c = (dx * nx + dy * ny) * math.cos(math.radians(alt))
                        if c > .02:
                            lit = sum(not R.hit(*p, dx, dy, math.tan(math.radians(alt))) for p in pts) / len(pts)
                            q[key] += lit * A * c * .5
            if W and not o.get("fixed") and not (opaque and o["kind"] == "garage"):
                c = nx * W[0] + ny * W[1]
                e = .5 * A
                if c > .34 and not opaque:
                    free = sum(not R.hit(*p, *W, 0, far=8) for p in pts) / len(pts)
                    q["inlet"] += e * c * free
                elif c <= .34 and not opaque:
                    q["outlet"] += e
    for v in stairs.values():
        for a, b in zip(v, v[1:]):
            links[a].append((b, 0)); links[b].append((a, 0))

    def reach(start, key, need):
        """Fewest doors from a room to another one with an inlet/outlet."""
        best, dq = {start: 0}, deque([start])
        while dq:
            n = dq.popleft()
            if n != start and info[n][key] >= need or n == start and info[n][key] >= need:
                return best[n], n
            for k, c in sorted(links[n], key=lambda t: t[1]):
                if info[k]["type"] in ("bath", "wc", "laundry", "store", "dressing", "lift"):
                    continue
                if best[n] + c < best.get(k, 9):
                    best[k] = best[n] + c
                    (dq.appendleft if c == 0 else dq.append)(k)
        return None, None

    for q in info.values():
        if W:
            di, fi = reach(q["id"], "inlet", .4)
            do, fo = reach(q["id"], "outlet", .4)
            q["wind_from"], q["wind_to"] = fi, fo
            if di is None or do is None:
                q["wind"] = "none"
            elif fi == q["id"] and do <= 1:
                q["wind"] = "direct"
            elif fo == q["id"] and di == 0:
                q["wind"] = "direct"      # one open space, wind crosses it
            else:
                q["wind"] = "indirect" if di + do <= 2 else "none"
        out.append(q)
    return out


AR = dict(direct="مباشرة", indirect="عبر باب", none="لا تصل")


SIDE = dict(north=0, east=90, south=180, west=270)


def facing(m, f, a, b):
    """Compass bearing an exterior wall segment looks to."""
    L = math.dist(a, b)
    nx, ny = -(b[1] - a[1]) / L, (b[0] - a[0]) / L
    if vlib.indoor(f).contains(Point((a[0] + b[0]) / 2 + nx * .3, (a[1] + b[1]) / 2 + ny * .3)):
        nx, ny = -nx, -ny
    return (math.degrees(math.atan2(nx, ny)) + m["site"].get("y_axis_bearing", 0)) % 360


def on_side(bearing, side):
    return abs((bearing - SIDE[side] + 180) % 360 - 180) <= 46


def client_rules(m):
    """rules.wet_avoid: sides without bathrooms. rules.window_prefer: {side, share} of habitable rooms."""
    ru, F = m["site"].get("rules", {}), []
    pref, have, miss = ru.get("window_prefer"), 0, []
    for f in vlib.floors(m):
        edge = vlib.indoor(f).boundary
        for r in vlib.rooms(f):
            lim = ru.get("client_min", {}).get(r["type"])
            # the rule is about the main room of its type, not a second lounge upstairs
            if lim and r is max((q for h in vlib.floors(m) for q in vlib.rooms(h) if q["type"] == r["type"]), key=lambda q: vlib.shape(q).area):
                from check import rmin
                g = vlib.net(m, f, r)
                w = rmin(g)
                if g.area < lim["area"] - .05 or w < lim["width"] - .02:
                    F.append(("ERROR", "ROOM-MIN", f"{r['name']} ({f['name']}) صافيه {g.area:.1f}م² وعرضه {w:.2f}م، والمطلوب {lim['area']}م² وعرض {lim['width']}م"))
            if r["type"] in ("bath", "wc", "laundry"):
                c = list(vlib.shape(r).exterior.coords)
                for a, b in zip(c, c[1:]):
                    g = LineString([a, b]).intersection(edge.buffer(.02))
                    if g.length > .3 and any(on_side(facing(m, f, a, b), s) for s in ru.get("wet_avoid", [])):
                        F.append(("ERROR", "WET-SIDE", f"{r['name']} ({f['name']}) على الواجهة الممنوعة للحمامات"))
            if pref and r["type"] in HAB:
                ok = any(o["kind"] in ("window", "slide") and vlib.is_exterior(f, o) and r["id"] in vlib.op_rooms(m, f, o)
                         and on_side(facing(m, f, o["a"], o["b"]), pref["side"]) for o in f["openings"])
                have += ok
                ok or miss.append(r["name"])
    if pref and have < pref["share"] * (have + len(miss)):
        F.append(("ERROR", "WINDOW-SIDE", f"{have} فقط من {have + len(miss)} غرف لها شباك على الجهة المطلوبة. الناقصة: " + "، ".join(miss)))
    return F


def findings(m):
    F = []
    for q in analyse(m):
        if q["type"] not in HAB:
            continue
        n = f"{q['name']} ({q['floor']})"
        if q.get("wind") in ("none", "indirect"):
            F.append(("WIND", f"{n}: الريح المحببة {AR[q['wind']]} (مدخل هواء فعلي {q['inlet']:.1f}م²)"))
        if q["winter"] < 4:
            F.append(("SUN-W", f"{n}: شمس الشتاء ضعيفة {q['winter']:.0f}م²·س في 21 ديسمبر"))
        if q["summer"] > 6 and q["summer"] > .6 * q["winter"]:
            F.append(("SUN-S", f"{n}: شمس صيف زائدة {q['summer']:.0f}م²·س في 21 يوليو مقابل {q['winter']:.0f} شتاءً"))
    return F


def table(m):
    L = ["| الفراغ | الطابق | شمس 21 ديسمبر (م²·س) | شمس 21 يوليو (م²·س) | مدخل هواء (م²) | مخرج هواء (م²) | الريح |", "|---|---|---|---|---|---|---|"]
    for q in analyse(m):
        if q["type"] in HAB + ("kitchen", "stair"):
            L.append(f"| {q['name']} | {q['floor']} | {q['winter']:.0f} | {q['summer']:.0f} | {q['inlet']:.1f} | {q['outlet']:.1f} | {AR.get(q.get('wind'), '-')} |")
    return "\n".join(L)
