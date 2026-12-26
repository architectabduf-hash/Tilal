"""SVG drawings: site/landscape plan, floor plans, elevations, sections, shadow studies."""
import json, math
from html import escape
from shapely import affinity
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
from vlib import *

INK, MID, LIGHT = "#22201d", "#8a837a", "#cfc8bd"
FONT = "'IBM Plex Sans Arabic',sans-serif"


class Svg:
    """World metres (y up) to SVG pixels."""

    def __init__(s, x0, y0, x1, y1, k=40):
        s.x0, s.y1, s.k = x0, y1, k
        s.w, s.h = (x1 - x0) * k, (y1 - y0) * k
        s.b, s.defs = [], []

    def p(s, x, y):
        return round((x - s.x0) * s.k, 1), round((s.y1 - y) * s.k, 1)

    def d(s, g):
        out = ""
        for q in polys(g):
            for r in [q.exterior, *q.interiors]:
                out += "M" + "L".join("%s %s" % s.p(x, y) for x, y in list(r.coords)[:-1]) + "Z"
        return out

    def poly(s, g, fill="none", stroke="none", sw=1.0, op=1, dash=None):
        d = s.d(g)
        if d:
            s.b.append(f'<path d="{d}" fill="{fill}" fill-rule="evenodd" stroke="{stroke}" stroke-width="{sw}"'
                       + (f' opacity="{op}"' if op != 1 else "") + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def line(s, a, b, stroke=INK, sw=1.0, dash=None):
        (x, y), (u, v) = s.p(*a), s.p(*b)
        s.b.append(f'<path d="M{x} {y}L{u} {v}" stroke="{stroke}" stroke-width="{sw}" fill="none"'
                   + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def circle(s, x, y, r, fill="none", stroke=INK, sw=1.0, op=1):
        u, v = s.p(x, y)
        s.b.append(f'<circle cx="{u}" cy="{v}" r="{r*s.k:.1f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" opacity="{op}"/>')

    def text(s, x, y, t, size=13, fill=INK, w=400, rot=0, anchor="middle", halo=None):
        u, v = s.p(x, y)
        r = f' transform="rotate({rot} {u} {v})"' if rot else ""
        hl = f' paint-order="stroke" stroke="{halo}" stroke-width="4" stroke-linejoin="round"' if halo else ""
        d = ' direction="rtl"' if anchor == "middle" and any("\u0600" <= ch <= "\u06ff" for ch in str(t)) else ""
        s.b.append(f'<text x="{u}" y="{v}" font-family="{FONT}" font-size="{size}" font-weight="{w}" fill="{fill}" '
                   f'text-anchor="{anchor}" dominant-baseline="central"{d}{r}{hl}>{escape(str(t))}</text>')

    def out(s):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {s.w:.0f} {s.h:.0f}">'
                f'<defs>{"".join(s.defs)}</defs>{"".join(s.b)}</svg>')


def color(m, k):
    v = m["facade"].get("materials", {}).get(k)
    return (v["color"] if v else None) or DEFAULT_MATS.get(k, "#cccccc")


def north(s, m, x, y, r=0.9):
    dx, dy = plan_dir(m, 0)
    s.circle(x, y, r, "#fff", INK, 1.2)
    tip = (x + dx * r, y + dy * r)
    l, q = (x - dx * r * .6 - dy * r * .45, y - dy * r * .6 + dx * r * .45), (x - dx * r * .3, y - dy * r * .3)
    rr = (x - dx * r * .6 + dy * r * .45, y - dy * r * .6 - dx * r * .45)
    s.poly(Polygon([tip, l, q]), INK, INK)
    s.poly(Polygon([tip, rr, q]), "#fff", INK)
    s.text(x + dx * r * 1.5, y + dy * r * 1.5, "ش", 15, w=600)


def scalebar(s, x, y, L=5):
    u = L / 5
    for i in range(5):
        s.poly(box(x + i * u, y, x + (i + 1) * u, y + 0.14 * u), INK if i % 2 == 0 else "#fff", INK, .8)
    s.text(x, y - .35 * u, "0", 11)
    s.text(x + L, y - .35 * u, f"{L} م", 11)


def dim(s, a, b, off, horiz=True, size=12):
    """Dimension line between coordinates a and b at offset position `off`."""
    if b - a < 0.05:
        return
    P0, P1 = ((a, off), (b, off)) if horiz else ((off, a), (off, b))
    s.line(P0, P1, MID, .8)
    for x, y in (P0, P1):
        s.line((x - .12, y - .12), (x + .12, y + .12), INK, 1.4)
    mx, my = (P0[0] + P1[0]) / 2, (P0[1] + P1[1]) / 2
    s.text(mx if horiz else mx - .22, my + .22 if horiz else my, f"{b-a:.2f}", size, rot=0 if horiz else -90)


def symbol(s, t):
    x, y, w, h = t["rect"]
    k, R, B = t["kind"], t.get("face", "down"), box(x, y, x + w, y + h)
    st = dict(stroke=MID, sw=1.0)

    def sub(u0, v0, u1, v1):
        """Box in local 0..1 coords; v runs from the back edge to the front."""
        f = {"down": lambda u, v: (x + u * w, y + h - v * h), "up": lambda u, v: (x + w - u * w, y + v * h),
             "right": lambda u, v: (x + v * w, y + u * h), "left": lambda u, v: (x + w - v * w, y + h - u * h)}[R]
        a, b = f(u0, v0), f(u1, v1)
        return box(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))

    if k == "bed":
        s.poly(B, "#fff", **st)
        s.poly(sub(.06, .04, .47, .22), "#fff", **st)
        s.poly(sub(.53, .04, .94, .22), "#fff", **st)
        s.poly(sub(0, .34, 1, 1), "#f0ece4", **st)
    elif k == "sofa":
        s.poly(B.buffer(-.02), "#f0ece4", **st)
        s.poly(sub(.1, .3, .9, .98), "#fff", **st)
        s.line(*[c for c in (sub(.5, .3, .5001, .98).bounds[:2], sub(.5, .3, .5001, .98).bounds[2:])], MID, 1)
    elif k == "table":
        n, long_x = max(1, int(max(w, h) / .65)), w >= h
        for i in range(n):
            for sd in (-1, 1):
                c = (i + .5) * max(w, h) / n
                cx, cy = (x + c, y + h / 2 + sd * (h / 2 + .12)) if long_x else (x + w / 2 + sd * (w / 2 + .12), y + c)
                s.poly(box(cx - .2, cy - .2, cx + .2, cy + .2), "#fff", **st)
        s.poly(B, "#f0ece4", **st)
    elif k == "wc":
        s.poly(sub(.1, 0, .9, .25), "#fff", **st)
        g = sub(.15, .25, .85, 1)
        s.poly(affinity.scale(Point(g.centroid).buffer(.5), g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1]), "#fff", **st)
    elif k in ("basin", "sink", "shower", "tub"):
        s.poly(B, "#fff", **st)
        if k == "shower":
            s.line((x, y), (x + w, y + h), LIGHT, 1)
            s.line((x, y + h), (x + w, y), LIGHT, 1)
        else:
            s.poly(B.buffer(-min(w, h) * .18).buffer(min(w, h) * .08), "#f4f7f7", **st)
    elif k == "car":
        s.poly(B.buffer(-.25).buffer(.25), "#f4f2ee", **st)
        s.poly(sub(.15, .25, .85, .42), "#fff", **st)
        s.poly(sub(.15, .72, .85, .84), "#fff", **st)
    elif k == "hob":
        s.poly(B, "#fff", **st)
        for u in (.28, .72):
            for v in (.28, .72):
                s.circle(x + u * w, y + v * h, min(w, h) * .14, "none", MID)
    elif k == "plant":
        s.circle(x + w / 2, y + h / 2, min(w, h) / 2, "#cfd8bb", "#8fa56b")
    else:  # counter, wardrobe, island, desk, rug, tv ...
        s.poly(B, "none" if k == "rug" else "#f7f4ee", stroke=LIGHT if k == "rug" else MID, sw=1)
        if k == "wardrobe":
            s.line((x, y), (x + w, y + h), LIGHT, 1)
        if k == "shaft":
            s.line((x, y), (x + w, y + h), MID, 1)
            s.line((x, y + h), (x + w, y), MID, 1)
        elif k in ("fridge", "oven", "washer", "dryer"):
            s.text(x + w / 2, y + h / 2, {"fridge": "ثلاجة", "oven": "فرن", "washer": "غسالة", "dryer": "مجفف"}[k], 8, MID, halo="#fff")


def stairs(s, m, f, r, has_up):
    g = net(m, f, r)
    x0, y0, x1, y1 = g.bounds
    n = max(4, math.ceil(f["h"] / .175))
    vert = (y1 - y0) >= (x1 - x0)

    def P(u, v):  # u across, v along
        if r.get("flip"):
            v = (y1 - y0 if vert else x1 - x0) - v
        return (x0 + u, y0 + v) if vert else (x0 + v, y0 + u)

    W, L = (x1 - x0, y1 - y0) if vert else (y1 - y0, x1 - x0)
    if r.get("stair") == "spiral":
        cx, cy, R, r0, a0, sw = spiral(r)
        n = risers(f["h"])
        at = lambda q, rr: (cx + rr * math.cos(math.radians(a0 + sw * q)), cy + rr * math.sin(math.radians(a0 + sw * q)))
        s.circle(cx, cy, R, "#fff", INK, 1.6)
        for i in range(n):
            s.line(at(i / (n - 1), r0), at(i / (n - 1), R), MID, .9)
        s.circle(cx, cy, r0, INK if r0 <= .2 else "#fff", INK, 1.2)
        w = r0 + (R - r0) * .6
        pts = [at(q / 40, w) for q in range(1, 38 if abs(sw) <= 330 else int(38 * 330 / abs(sw)))]
        if not has_up:  # seen from the arrival floor the arrow runs down
            pts = pts[:5:-1] if "landing" in r else pts[::-1]
        for a, b in zip(pts, pts[1:]):
            s.line(a, b, INK, 1)
        s.circle(*pts[0], .06, INK)
        (px, py), (qx, qy) = pts[-2], pts[-1]
        q = math.dist(pts[-2], pts[-1])
        dx, dy = (qx - px) / q, (qy - py) / q
        s.poly(Polygon([(qx + dx * .2, qy + dy * .2), (qx - dy * .1, qy + dx * .1), (qx + dy * .1, qy - dx * .1)]), INK)
        if "landing" in r:
            q = r["landing"]
            s.poly(Polygon(q["poly"]), "#f3f0ea", INK, 1.2)
            for ln in q.get("guard", {}).get("lines", []):
                for a, b in zip(ln, ln[1:]):
                    s.line(a, b, "#fff", 5)
                    s.line(a, b, INK, 2.6)
            s.text(*Polygon(q["poly"]).centroid.coords[0], f"بسطة {q['z']:+.2f}", 9.5, MID, halo="#fff")
            s.text(*at(.5, R * .62), "نزول", 10, MID, halo="#fff")
        else:
            s.text(*at(-.06, R * .75), "صعود" if has_up else "نزول", 10, MID, halo="#fff")
        return
    if r.get("stair", "u") == "u":
        k = math.ceil(n / 2) - 1
        run = min(k * .28, L - 1.0)
        for i in range(k + 1):
            v = L - 1.1 - run + i * run / k if L - 1.1 - run > 0 else i * run / k
            s.line(P(0, v), P(W / 2 - .06, v), MID, 1)
            s.line(P(W / 2 + .06, v), P(W, v), MID, 1)
        s.line(P(W / 2, max(0, L - 1.1 - run)), P(W / 2, L - 1.1), INK, 1.4)
        a = [P(W * .25, .25), P(W * .25, L - .55), P(W * .75, L - .55), P(W * .75, .4)]
    else:
        k = n - 1
        for i in range(k + 1):
            s.line(P(0, min(i * .28, L)), P(W, min(i * .28, L)), MID, 1)
        a = [P(W / 2, .2), P(W / 2, min(k * .28, L) - .1)]
    for i in range(len(a) - 1):
        s.line(a[i], a[i + 1], INK, 1)
    (ax, ay), (bx, by) = a[-2], a[-1]
    q = math.dist(a[-2], a[-1]) or 1
    dx, dy = (bx - ax) / q, (by - ay) / q
    s.poly(Polygon([(bx + dx * .2, by + dy * .2), (bx - dy * .1, by + dx * .1), (bx + dy * .1, by - dx * .1)]), INK)
    s.text(*P(W * .25, .55), "صعود" if has_up else "نزول", 10, MID, halo="#fff")


def tree(s, t, sp, mono=False):
    x, y, r = t["x"], t["y"], canopy(t, sp) / 2
    c = sp.get("color", "#7f9a5a")
    s.circle(x, y, r, "none" if mono else c, "#a9b58f" if mono else "#5e7440", .9, 1 if mono else .5)
    n = 16 if sp.get("form") == "palm" else 9
    for i in range(n):
        a = 2 * math.pi * i / n + x
        r0 = 0 if sp.get("form") == "palm" else r * .45
        s.line((x + r0 * math.cos(a), y + r0 * math.sin(a)), (x + r * .92 * math.cos(a + .12), y + r * .92 * math.sin(a + .12)),
               "#a9b58f" if mono else "#5e7440", .7)
    s.circle(x, y, .09, "#6b5136", "none")


def landscape_base(s, m, colour=True):
    P = plot(m)
    s.poly(P, color(m, "ground") if colour else "#fbfaf7", op=.45 if colour else 1)
    for x in site_solids(m):
        if x["tag"] in ("paving", "beds", "lawn", "water"):
            s.poly(x["poly"], color(m, x["mat"]) if colour else {"water": "#e3f0f2"}.get(x["tag"], "#fbfaf7"),
                   "#fff" if colour else LIGHT, .8)
        elif x["tag"] in ("boundary", "gate"):
            s.poly(x["poly"], INK if x["tag"] == "boundary" else "#fff", INK, .8)
    s.poly(P, stroke=INK, sw=1.2, dash="14 4 3 4")


def roads(s, m):
    pc = m["site"]["plot"]
    P = plot(m)
    ccw = Polygon(pc).exterior.is_ccw
    for i, e in enumerate(m["site"]["edges"]):
        a, b = pc[i], pc[(i + 1) % len(pc)]
        L = math.dist(a, b)
        nx, ny = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        if not ccw:
            nx, ny = -nx, -ny
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        rot = -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        rot = (rot + 90) % 180 - 90
        if e.get("type") == "street":
            s.poly(Polygon([(a[0] + nx * .8, a[1] + ny * .8), (b[0] + nx * .8, b[1] + ny * .8),
                            (b[0] + nx * 2.6, b[1] + ny * 2.6), (a[0] + nx * 2.6, a[1] + ny * 2.6)]), "#e4e2de")
        lab = e["name"] + (f" — عرض {e['road_width']}م" if e.get("road_width") else "")
        s.text(mx + nx * 1.7, my + ny * 1.7, lab, 14, rot=rot, w=600)


def setback_lines(s, m):
    pc, P = m["site"]["plot"], plot(m)
    buildable = P
    for i, e in enumerate(m["site"]["edges"]):
        buildable = buildable.difference(LineString([pc[i], pc[(i + 1) % len(pc)]]).buffer(e["setback"], cap_style="square"))
    s.poly(buildable, stroke="#c0503a", sw=1.3, dash="9 5")
    return buildable


def site_plan(m, win=None):
    """Whole plot, or the window `win` around the house on large plots."""
    x0, y0, x1, y1 = win or plot(m).bounds
    u = max(1, max(x1 - x0, y1 - y0) / 45)  # drawing furniture grows with the plot
    s = Svg(x0 - 4 * u, y0 - 4.5 * u, x1 + 4 * u, y1 + 4 * u, 34 / u)
    roads(s, m)
    landscape_base(s, m)
    alt, az = sun(m["site"]["lat"], m["site"]["lon"], local(m, 3, 21, 15))
    sh = shadow(m, alt, az)
    if sh is not None:
        s.poly(sh.intersection(plot(m)), "#2b2a35", op=.22)
    fl = floors(m)
    for r in rooms(fl[0], True):
        s.poly(shape(r).difference(outer(m, fl[0])), color(m, r.get("mat", "paving")), "#fff", 1)
        c = shape(r).representative_point()
    for i, f in enumerate(fl):
        s.poly(outer(m, f), "#f7f4ee" if i else "#ebe6dc", INK, 2.2)
        s.poly(outer(m, f).buffer(-.2, **MITRE), stroke=MID, sw=.8)
    setback_lines(s, m)
    sp = {q["id"]: q for q in m["landscape"].get("species", [])}
    for t in m["landscape"].get("trees", []):
        if t["species"] in sp:
            tree(s, t, sp[t["species"]])
    for k in ("water", "paving", "lawn", "beds"):
        for q in m["landscape"].get(k, []):
            if q.get("label", k == "water"):
                c = shape(q).representative_point()
                if win is None and u >= 2 and box(*focus(m)).contains(c):
                    continue  # labelled on the enlarged villa sheet
                s.text(c.x, c.y, q["name"], 13, w=600, halo="#ffffffcc")
    c = outer(m, fl[-1]).representative_point()
    s.text(c.x, c.y, "الفيلا", 17 if u < 2 else 12, w=600, halo="#fff")
    gt = m["landscape"].get("boundary", {}).get("gates", [])
    for g in gt:
        gx = (g["a"][0] + g["b"][0]) / 2
        if win is None and u >= 2 and abs(g["a"][0] - g["b"][0]) < abs(g["a"][1] - g["b"][1]):
            gx += 3.6 * u * (1 if gx < (x0 + x1) / 2 else -1)  # keep clear of the street name
        s.text(gx, (g["a"][1] + g["b"][1]) / 2 + .55, g["name"], 11, w=600, halo="#fff")
    north(s, m, x1 + 2 * u, y1 + 1.6 * u, .9 * u)
    scalebar(s, x0, y0 - 3.7 * u, 5 if u < 2 else 10 if u < 3 else 50)
    return s.out()


def axes(vals):
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > .35:
            out.append(v)
    return out


def floor_plan(m, i, structural=False):
    f = floors(m)[i]
    body = unary_union([outer(m, q) for q in floors(m)] + [shape(r) for q in floors(m) for r in rooms(q, True)])
    x0, y0, x1, y1 = body.bounds
    s = Svg(x0 - 4, y0 - 4.2, x1 + 3.4, y1 + 4, 44)
    if i == 0 and not structural:
        cid = "c0"
        s.defs.append(f'<clipPath id="{cid}"><rect width="{s.w:.0f}" height="{s.h:.0f}"/></clipPath>')
        s.b.append('<g opacity=".55">')
        landscape_base(s, m, False)
        sp = {q["id"]: q for q in m["landscape"].get("species", [])}
        for t in m["landscape"].get("trees", []):
            if t["species"] in sp:
                tree(s, t, sp[t["species"]], True)
        s.b.append("</g>")
    elif i:
        s.poly(outer(m, floors(m)[i - 1]), "#faf8f4", LIGHT, 1, dash="6 4")
    o = outer(m, f)
    for r in rooms(f, True):
        s.poly(shape(r).difference(o), "#f3f0ea", MID, 1.2)
    s.poly(o, "#fff")
    for r in rooms(f):
        g = net(m, f, r)
        if r["type"] in ("bath", "wc", "laundry"):
            s.poly(g, "#eef3f3")
        elif r["type"] == "void":
            x, y, u, v = g.bounds
            s.line((x, y), (u, v), LIGHT, 1, "8 5")
            s.line((x, v), (u, y), LIGHT, 1, "8 5")
    if not structural:
        for r in f["rooms"]:
            for t in r.get("furniture", []):
                symbol(s, t)
            if r["type"] == "stair":
                stairs(s, m, f, r, i + 1 < len(floors(m)))
    ext, inn = walls(m, f)
    ops = f.get("openings", [])
    cut = unary_union([op_shape(m, f, q) for q in ops]) if ops else Polygon()
    s.poly(unary_union([ext, inn]).difference(cut), "#d9d5cd" if structural else INK, MID if structural else "none")
    for q in ops:
        a, b = q["a"], q["b"]
        L = math.dist(a, b)
        t = thick(m)[0 if is_exterior(f, q) else 1]
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        if q["kind"] in ("window", "slide"):
            s.poly(LineString([a, b]).buffer(t / 2, cap_style="flat"), "#fff", INK, 1)
            if q["kind"] == "window":
                s.line(a, b, INK, 1)
            else:
                for j, sd in ((0, 1), (1, -1)):
                    p = (a[0] + ux * L * j * .48 - uy * .04 * sd, a[1] + uy * L * j * .48 + ux * .04 * sd)
                    s.line(p, (p[0] + ux * L * .52, p[1] + uy * L * .52), INK, 2)
        elif q["kind"] == "garage":
            s.line(a, b, INK, 1.4, "10 5")
        elif q["kind"] == "door" and not structural:
            # swing into the smaller room, or inwards from outside
            ra, rb = op_rooms(m, f, q)
            ar = {r["id"]: shape(r).area for r in rooms(f)}
            sd = 1 if ar.get(ra, 1e9) <= ar.get(rb, 1e9) else -1
            if "into" in q and q["into"] in (ra, rb):
                sd = 1 if q["into"] == ra else -1
            leaves = [(a, 1, L)] if L <= 1.25 else [(a, 1, L / 2), (b, -1, L / 2)]
            for h, dr, w in leaves:
                tip = (h[0] - uy * sd * w, h[1] + ux * sd * w)
                end = (h[0] + ux * dr * w, h[1] + uy * dr * w)
                s.line(h, tip, INK, 1.8)
                (p, q1), (u, v) = s.p(*tip), s.p(*end)
                cr = (tip[0] - h[0]) * (end[1] - h[1]) - (tip[1] - h[1]) * (end[0] - h[0])
                s.b.append(f'<path d="M{p} {q1}A{w*s.k:.1f} {w*s.k:.1f} 0 0 {1 if cr < 0 else 0} {u} {v}" fill="none" stroke="{MID}" stroke-width=".9"/>')
    # columns, grid and dimensions
    cols = columns(m, f["id"])
    X, Y = axes([c["x"] for c in cols]), axes([c["y"] for c in cols])
    for n, x in enumerate(X):
        s.line((x, y0 - 1.6), (x, y1 + 2.4), "#b9b2a6", .7, "16 4 3 4")
        s.circle(x, y1 + 2.8, .38, "#fff", INK, 1.1)
        s.text(x, y1 + 2.8, n + 1, 13, w=600)
    for n, y in enumerate(Y):
        s.line((x0 - 2.4, y), (x1 + 1.6, y), "#b9b2a6", .7, "16 4 3 4")
        s.circle(x0 - 2.8, y, .38, "#fff", INK, 1.1)
        s.text(x0 - 2.8, y, chr(65 + n), 13, w=600)
    if structural:
        for r in rooms(f):
            if "landing" in r:
                g = net(m, f, r)
                s.poly(g.difference(Polygon(r["landing"]["poly"])), "#f7f4ee", MID, .8, dash="5 4")
                s.poly(Polygon(r["landing"]["poly"]), "#e3d9c6", INK, 1)
                s.text(g.centroid.x, g.centroid.y + .3, "فتحة الدرج", 11, MID)
                s.text(*Polygon(r["landing"]["poly"]).centroid.coords[0], "بسطة معدنية", 9.5, INK)
        for w in m["structure"].get("shear_walls", []):
            if f["id"] in w.get("floors", [f["id"]]):
                g = shape(w)
                s.poly(g, "#d98a3d", "#8a4b12", 1)
                s.text(g.centroid.x, g.centroid.y, w["id"], 11, "#8a4b12", 600, halo="#fff")
    for c in cols:
        s.poly(col_shape(c), "#b0402c" if structural else INK, INK, 1)
        if structural:
            s.text(c["x"] + .45, c["y"] + .42, c["id"], 11, "#b0402c", 600, halo="#fff")
    if structural:
        by = {c["id"]: c for c in columns(m)}
        for b in m["structure"].get("beams", []):
            if b.get("floor", f["id"]) == f["id"] and b["from"] in by and b["to"] in by:
                p, q = by[b["from"]], by[b["to"]]
                s.poly(LineString([(p["x"], p["y"]), (q["x"], q["y"])]).buffer(b.get("w", .25) / 2, cap_style="flat"), stroke="#b0402c", sw=.9, dash="7 4")
    ox0, oy0, ox1, oy1 = o.bounds
    dim(s, ox0, ox1, y1 + 1.8)
    dim(s, oy0, oy1, x0 - 1.8, False)
    for A, hz, off in ((X, True, y1 + 1.0), (Y, False, x0 - 1.0)):
        for a, b in zip(A, A[1:]):
            dim(s, a, b, off, hz, 11)
    if not structural:
        for r in f["rooms"]:
            g = net(m, f, r)
            if g.is_empty:
                continue
            c = Point(r["label"]) if "label" in r else (g.centroid if g.contains(g.centroid) else g.representative_point())
            w, h = dims(g)
            small = min(w, h) < 1.9 or g.area < 6
            rot = -90 if small and h > w * 1.6 and w < 1.7 else 0
            sz = 11 if small else 15
            dy = (0, .3) if not rot else (.3, 0)
            s.text(c.x - dy[0] / 2, c.y + dy[1] / 2, r["name"], sz, w=600, rot=rot, halo="#fff")
            if r["type"] not in ("stair", "lift", "void"):
                sub = f"{g.area:.1f} م²" if small or "poly" in r else f"{w:.2f} × {h:.2f}  |  {g.area:.1f} م²"
                s.text(c.x + dy[0] * .7, c.y - dy[1] * .75, sub, 9.5 if small else 11, "#5d574f", rot=rot, halo="#fff")
        for v, lab in section_cuts(m):
            if lab == "أ":
                s.line((x0 - 1.4, v), (x0 - .3, v), "#b0402c", 2.4)
                s.line((x1 + .3, v), (x1 + 1.4, v), "#b0402c", 2.4)
                s.text(x1 + 1.8, v, lab, 15, "#b0402c", 600)
            else:
                s.line((v, y0 - 1.4), (v, y0 - .3), "#b0402c", 2.4)
                s.line((v, y1 + .3), (v, y1 + .8), "#b0402c", 2.4)
                s.text(v, y0 - 1.8, lab, 15, "#b0402c", 600)
    north(s, m, x1 + 2.2, y1 + 2.4, .75)
    scalebar(s, x0, y0 - 3.4)
    return s.out()


def section_cuts(m):
    b = outer(m, floors(m)[0]).centroid
    c = m["plan"].get("sections", {})
    return [(c.get("y", b.y), "أ"), (c.get("x", b.x), "ب")]


def shade(hexc, k):
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    t = 255 if k > 0 else 0
    k = abs(k)
    return "#%02x%02x%02x" % tuple(round(c + (t - c) * k) for c in (r, g, b))


def faces(m, side, items):
    """Visible vertical faces as (depth, u-range, z-range); true orthographic projection."""
    (nx, ny), U = SIDES[side]
    out = []
    for s in items:
        for j, ring in enumerate([s["poly"].exterior, *s["poly"].interiors]):
            c = list(ring.coords)
            ccw = ring.is_ccw
            hole = j > 0
            for a, b in zip(c, c[1:]):
                L = math.dist(a, b)
                if L < 1e-6:
                    continue
                ex, ey = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
                if ccw == hole:
                    ex, ey = -ex, -ey
                if ex * nx + ey * ny > .1:
                    u, v = sorted((U(*a), U(*b)))
                    d = ((a[0] + b[0]) * nx + (a[1] + b[1]) * ny) / 2
                    ds = [p[0] * nx + p[1] * ny for p in s["poly"].exterior.coords]
                    out.append((round(d, 3), box(u, s["z0"], v, s["z1"]), s["mat"], s["tag"], min(ds)))
    return out


def elevation(m, side):
    # large gardens hold walls and pergolas far from the house: keep what stands near it
    near = unary_union([outer(m, f) for f in floors(m)]).buffer(6, join_style="mitre")
    lo, hi = sorted(SIDES[side][1](*p) for p in (near.bounds[:2], near.bounds[2:]))
    win = box(lo, -5, hi, 99)
    items = [s for s in solids(m) if s["tag"] != "inner" and s["poly"].intersects(near)]
    F = [(d, g, *r) for d, b, *r in faces(m, side, items) for g in polys(b.intersection(win))]
    grp = {}
    for d, b, mat, tag, dm in F:
        grp.setdefault((d, mat, tag), []).append(b)
    us = [v for _, b, *_ in F for v in (b.bounds[0], b.bounds[2])]
    u0, u1, zt = min(us), max(us), max(max(b.bounds[3] for _, b, *_ in F), top_z(m))
    s = Svg(u0 - 4.6, -1.9, u1 + 3, zt + 1.6, 44)
    (nx, ny), U = SIDES[side]
    sp = {q["id"]: q for q in m["landscape"].get("species", [])}
    for t in m["landscape"].get("trees", []):
        if t["species"] in sp:
            q, u = sp[t["species"]], U(t["x"], t["y"])
            if u0 - 4 < u < u1 + 2.6:
                s.line((u, 0), (u, q["height"] * .8), "#d5d3c4", 5)
                e = affinity.scale(Point(u, q["height"] * .78).buffer(1), q["canopy"] / 2, q["height"] * .25)
                s.poly(e.intersection(box(u0 - 4.6, 0, u1 + 3, zt + 1.6)), "#dfe3d2", op=.8)
    dmax = max(d for d, *_ in F)
    dmin = min(d for d, *_ in F)
    casters = [x for x in F if x[3] not in ("glass", "guard", "frame", "door")]
    for (d, mat, tag), bs in sorted(grp.items(), key=lambda k: (k[0][0], k[0][2] == "frame")):
        g = unary_union(bs)
        far = .16 * (dmax - d) / max(dmax - dmin, 1)
        if tag == "guard":
            s.poly(g, "#bcd0d4", MID, .8, op=.55)
            continue
        base = color(m, mat)
        s.poly(g, shade(base, far), shade(base, -.45), 1.1 if tag == "wall" else .7)
        if tag == "glass":
            for b in polys(g):
                x0, y0, x1, y1 = b.bounds
                w = min(x1 - x0, y1 - y0)
                s.poly(Polygon([(x0, y0), (x0 + w * .5, y0), (x1, y1 - (y1 - y0) * .25), (x1, y1), (x1 - w * .2, y1)]).buffer(0).intersection(b), "#fff", op=.13)
        # 45-degree drafting shadow from everything in front
        sh = []
        for D, b, _, _, D0 in casters:
            if D - d > .04:
                a0, a1 = max(D0 - d, 0), D - d
                x0, y0, x1, y1 = b.bounds
                if x0 + a0 > g.bounds[2] or x1 + a1 < g.bounds[0]:
                    continue
                sh.append(MultiPoint([(x + a, y - a) for a in (a0, a1) for x in (x0, x1) for y in (y0, y1)]).convex_hull)
        if sh and tag != "frame":
            s.poly(unary_union(sh).intersection(g), "#1d1b26", op=.27)
    s.line((u0 - 4.6, 0), (u1 + 3, 0), INK, 3)
    s.poly(box(u0 - 4.6, -.35, u1 + 3, 0), "#e9e5dc")
    levels(s, m, u0 - 1.2, u0 - 4.4)
    s.text((u0 + u1) / 2, -1.2, side_name(m, side), 19, w=600)
    scalebar(s, u1 - 3.5, -1.2)
    return s.out()


def levels(s, m, u, u2):
    L = [(0, "الأرض")] + [(f["z"], f["name"]) for f in floors(m)] + \
        [(floors(m)[-1]["z"] + floors(m)[-1]["h"], "السطح"), (high_z(m), "أعلى نقطة" if high_z(m) > top_z(m) + .02 else "الدروة")]
    last = -9
    for z, n in L:
        s.line((u2 + 1.6, z), (u + .7, z), MID, .8, "10 4")
        s.poly(Polygon([(u + .5, z), (u + .65, z + .2), (u + .35, z + .2)]), INK)
        if z - last > .35:
            s.text(u - .1, z + .2, f"{z:+.2f}", 11, w=600)
            s.text(u - 1.4, z + .2, n, 11)
        last = z


def section(m, axis):
    """axis 'أ' cuts along x at y=v; 'ب' cuts along y at x=v."""
    v = dict((b, a) for a, b in section_cuts(m))[axis]
    P, F = plot(m).bounds, focus(m)
    cut = LineString([(P[0] - 1, v), (P[2] + 1, v)]) if axis == "أ" else LineString([(v, P[1] - 1), (v, P[3] + 1)])
    ix = 0 if axis == "أ" else 1

    def spans(g):
        x = g.intersection(cut)
        return [(q.bounds[ix], q.bounds[ix + 2]) for q in getattr(x, "geoms", [x]) if q.length > 1e-4]

    P = list(F)
    H = unary_union([outer(m, f) for f in floors(m)]).bounds
    P[ix], P[ix + 2] = max(P[ix], H[ix] - 9), min(P[ix + 2], H[ix + 2] + 11)
    s = Svg(P[ix] - 2.6, -3.2, P[ix + 2] + 2.6, top_z(m) + 1.8, 38)
    s.poly(box(P[ix] - 2.6, -2.4, P[ix + 2] + 2.6, 0), "#e6dfd1")
    for f in floors(m):
        for r in rooms(f):
            for a, b in spans(net(m, f, r)):
                s.poly(box(a, f["z"], b, f["z"] + f["h"] - SLAB), "#fff" if r["type"] != "void" else "#f6fafb", LIGHT, .8)
    for t in site_solids(m):
        for a, b in spans(t["poly"]):
            if t["tag"] != "ground":
                s.poly(box(a, t["z0"], b, t["z1"]), INK if t["tag"] == "boundary" else color(m, t["mat"]))
    for t in solids(m):
        for a, b in spans(t["poly"]):
            heavy = t["tag"] in ("wall", "inner", "slab", "roof", "column", "terrace")
            s.poly(box(a, t["z0"], b, t["z1"]), INK if heavy else ("#b9b1a3" if t["tag"] == "plinth" else color(m, t["mat"])),
                   INK if heavy else "none", .5)
    for f in floors(m):
        for r in rooms(f):
            for a, b in spans(net(m, f, r)):
                if b - a > 1.3:
                    s.text((a + b) / 2, f["z"] + 1.5, r["name"], 13 if b - a > 2.4 else 10, w=600)
                    if b - a > 2.4:
                        s.text((a + b) / 2, f["z"] + 1.05, f"ارتفاع صافي {f['h']-SLAB:.2f}", 10, MID)
    sp = {q["id"]: q for q in m["landscape"].get("species", [])}
    for t in m["landscape"].get("trees", []):
        c = (t["x"], t["y"])
        if t["species"] in sp and abs(c[1 - ix] - v) < 3 and P[ix] < c[ix] < P[ix + 2] and Point(c).distance(outer(m, floors(m)[0])) > .5:
            q = sp[t["species"]]
            s.line((c[ix], 0), (c[ix], q["height"] * .8), "#a08c6c", 4)
            s.poly(affinity.scale(Point(c[ix], q["height"] * .78).buffer(1), q["canopy"] / 2, q["height"] * .25), "#9fb07c", op=.55)
    s.line((P[ix] - 2.6, 0), (P[ix + 2] + 2.6, 0), INK, 2.4)
    s.text((P[ix] + P[ix + 2]) / 2, -2.8, f"مقطع {axis} – {axis}", 18, w=600)
    x = P[ix] - 1.0
    for z in [0] + [f["z"] for f in floors(m)] + [floors(m)[-1]["z"] + floors(m)[-1]["h"], high_z(m)]:
        if z == 0 and floors(m)[0]["z"] < .4:
            continue
        s.text(x, z + .15, f"{z:+.2f}", 11)
        s.line((x - .6, z), (x + .6, z), INK, 1)
    return s.out()


def shadows(m):
    """Plot shadow diagrams plus sunlit share of each pool by the hour."""
    x0, y0, x1, y1 = focus(m, 22)
    W, H = x1 - x0 + 5, y1 - y0 + 5.5
    S = [(12, 21, "21 ديسمبر"), (3, 21, "21 مارس"), (6, 21, "21 يونيو")]
    T = [9, 12, 15.5]
    big = Svg(0, 0, W * 3, H * 3, 14)
    seen = {}

    def cast(mo, da, h):
        if (mo, da, h) not in seen:
            seen[mo, da, h] = shadow(m, *sun(m["site"]["lat"], m["site"]["lon"], local(m, mo, da, h)))
        return seen[mo, da, h]

    big.defs.append(f'<clipPath id="cell"><rect width="{W*14-6:.0f}" height="{H*14:.0f}"/></clipPath>')
    for r, (mo, da, lab) in enumerate(S):
        for c, h in enumerate(T):
            alt, az = sun(m["site"]["lat"], m["site"]["lon"], local(m, mo, da, h))
            k = Svg(x0 - 2.5, y0 - 3, x1 + 2.5, y1 + 2.5, 14)
            landscape_base(k, m)
            sh = cast(mo, da, h)
            if sh is not None:
                k.poly(sh.intersection(plot(m).buffer(2.4)), "#23222e", op=.42)
            k.poly(unary_union([outer(m, f) for f in floors(m)]), "#fff", INK, 1.4)
            hh = f"{int(h)}:{round((h % 1) * 60):02d}"
            dx, dy = plan_dir(m, az)
            C = Point((x0 + x1) / 2, (y0 + y1) / 2)
            k.circle(C.x + dx * (x1 - x0) * .56, C.y + dy * (y1 - y0) * .54, .7, "#eaa21b", "#fff", 1.5)
            k.text((x0 + x1) / 2, y0 - 1.6, f"{lab} — {hh}  (ارتفاع الشمس {alt:.0f}°)", max(15, min(34, W * 14 / 26)), w=600, halo="#fff")
            big.b.append(f'<g clip-path="url(#cell)" transform="translate({c*W*14:.0f} {r*H*14:.0f})">{"".join(k.b)}</g>')
    pools = []
    for w in m["landscape"].get("water", []):
        for mo, da, lab in S:
            g, tot, lit = shape(w), 0, 0
            row = {}
            for h in range(7, 19):
                sh = cast(mo, da, h)
                if sh is None:
                    continue
                row[h] = round(100 * (1 - g.intersection(sh).area / g.area))
            pools.append(dict(name=w["name"], date=lab, sunlit_pct_by_hour=row))
    return big.out(), pools


def sun_path(m):
    """Solar geometry, winds and views around the plot."""
    R = 10
    s = Svg(-14.5, -13.5, 14.5, 13.5, 30)
    for r, lab in ((R, "0°"), (R * 2 / 3, "30°"), (R / 3, "60°")):
        s.circle(0, 0, r, "none", LIGHT, 1)
        s.text(.55, r - .3, lab, 10, MID)
    for b in range(0, 360, 45):
        dx, dy = plan_dir(m, b)
        s.line((0, 0), (dx * R, dy * R), "#e6e1d7", 1)
        n = {0: "شمال", 45: "ش.ق", 90: "شرق", 135: "ج.ق", 180: "جنوب", 225: "ج.غ", 270: "غرب", 315: "ش.غ"}[b]
        s.text(dx * (R + .8), dy * (R + .8), n, 14 if b % 90 == 0 else 11, w=600 if b % 90 == 0 else 400)
    b = plot(m).bounds
    k = 5.2 / max(b[2] - b[0], b[3] - b[1])
    tr = lambda g: affinity.scale(affinity.translate(g, -(b[0] + b[2]) / 2, -(b[1] + b[3]) / 2), k, k, origin=(0, 0))
    s.poly(tr(plot(m)), "#f3eee4", INK, 1.4)
    if floors(m):
        s.poly(tr(outer(m, floors(m)[0])), "#d9d2c4", INK, 1)
    for mo, col, lab in ((6, "#d9542b", "21 يونيو"), (3, "#e0a01c", "21 مارس"), (12, "#3d7ea6", "21 ديسمبر")):
        pts = []
        for q in range(4 * 4, 21 * 4):
            alt, az = sun(m["site"]["lat"], m["site"]["lon"], local(m, mo, 21, q / 4))
            if alt > 0:
                dx, dy = plan_dir(m, az)
                r = R * (90 - alt) / 90
                pts.append((dx * r, dy * r))
                if q % 12 == 0:
                    s.circle(dx * r, dy * r, .16, col, "#fff", 1)
                    s.text(dx * r, dy * r + .45, f"{q//4}:00", 10, col, halo="#fff")
        for a, c in zip(pts, pts[1:]):
            s.line(a, c, col, 2.6)
        if pts:
            s.text(pts[0][0], pts[0][1] - .6, lab, 12, col, 600, halo="#fff")
    for i, w in enumerate(m["site"].get("wind", [])):
        dx, dy = plan_dir(m, w["from"])
        col = "#2f7f79" if w.get("good", True) else "#a0622d"
        A, B = (dx * 13, dy * 13), (dx * 11.7, dy * 11.7)
        for o in (-.5, 0, .5):
            s.line((A[0] - dy * o, A[1] + dx * o), (B[0] - dy * o, B[1] + dx * o), col, 2.4)
        s.poly(Polygon([(dx * 11.1, dy * 11.1), (B[0] - dy * .8, B[1] + dx * .8), (B[0] + dy * .8, B[1] - dx * .8)]), col)
        ha = "start" if dx < -.3 else "end" if dx > .3 else "middle"
        s.text(max(-12.6, min(12.6, dx * 13)), max(-13.1, min(13.1, dy * 13 + (.9 if dy >= 0 else -.9))), w["name"], 12, col, 600, halo="#fff")
    for v in m["site"].get("views", []):
        dx, dy = plan_dir(m, v["bearing"])
        a = math.radians(14)
        pts = [(0, 0)] + [((dx * math.cos(t) - dy * math.sin(t)) * 8.6, (dx * math.sin(t) + dy * math.cos(t)) * 8.6) for t in (-a, 0, a)]
        s.poly(Polygon(pts), "#6d9b4b" if v.get("good", True) else "#b0402c", op=.18)
        s.text(dx * 7.6, dy * 7.6, v["name"], 12, "#486a30" if v.get("good", True) else "#b0402c", 600, halo="#fff")
    return s.out()


def draw_all(m):
    d = m["dir"] / "drawings"
    d.mkdir(parents=True, exist_ok=True)
    for old in d.glob("*.svg"):
        old.unlink()
    out = {"01-sun-path": sun_path(m)}
    if floors(m):
        out["02-site"] = site_plan(m)
        if focus(m) != plot(m).bounds:
            out["03-site-villa"] = site_plan(m, focus(m))
        for i, f in enumerate(floors(m)):
            out[f"1{i}-plan-{f['id']}"] = floor_plan(m, i)
            if columns(m, f["id"]):
                out[f"4{i}-structure-{f['id']}"] = floor_plan(m, i, True)
        for i, sd in enumerate(SIDES):
            out[f"2{i}-elev-{sd}"] = elevation(m, sd)
        out["30-section-a"], out["31-section-b"] = section(m, "أ"), section(m, "ب")
        out["50-shadows"], pools = shadows(m)
        (d / "pool-sun.json").write_text(json.dumps(pools, ensure_ascii=False, indent=1), "utf-8")
        (d / "areas.json").write_text(json.dumps(areas(m), ensure_ascii=False, indent=1), "utf-8")
    for n, t in out.items():
        (d / f"{n}.svg").write_text(t, "utf-8")
    (d / "manifest.json").write_text(json.dumps(dict(model_hash=model_hash(m), sheets=sorted(out))), "utf-8")
    return sorted(out)
