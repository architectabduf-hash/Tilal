"""Measured design review. Every finding is computed from the model, not judged."""
import json, math
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
from vlib import *


def blocked_paths(m):
    """Low walls that cut a walking surface in two: (wall id, surface name)."""
    lows = [(q.get("id", ""), shape(q), q.get("mat")) for q in m["facade"].get("features", [])
            if q.get("kind") == "box" and q.get("z0", 0) < .3 and .15 < q.get("z1", 0) < 2.2]
    out = []
    for p in m["landscape"].get("paving", []):
        g = shape(p)
        for i, w, mat in lows:
            if mat != p.get("mat") and g.intersects(w) and not g.within(w.buffer(.05)):
                if len([k for k in polys(g.difference(w)) if k.area > .5]) > len(polys(g)):
                    out.append((i, p["name"]))
    return out


def bath_passage(g, r, ops):
    """Widest person (circle diameter) that can go from a door to every fixture; 0 if even 0.4 m fails."""
    F = [(q["kind"], box(q["rect"][0], q["rect"][1], q["rect"][0] + q["rect"][2], q["rect"][1] + q["rect"][3])) for q in r.get("furniture", [])]
    doors = [LineString([o["a"], o["b"]]).centroid for o in ops
             if o["kind"] in ("door", "open", "slide") and LineString([o["a"], o["b"]]).distance(g) < .25]
    use = [q for k, q in F if k in ("wc", "basin", "sink", "shower", "tub")]
    if not doors or not use:
        return 1
    free = g.difference(unary_union([q for _, q in F]))
    for cm in range(90, 39, -5):
        rad = cm / 200
        for p in polys(free.buffer(-rad + .005)):
            if any(p.distance(d) < rad + .2 for d in doors) and all(p.distance(q) < rad + .08 for q in use):
                return cm / 100
    return 0


# type: (min area m2, min clear width m, needs a window)
ROOM_MIN = {
    "majlis": (20, 4.0, True), "living": (20, 4.0, True), "dining": (12, 3.0, True),
    "kitchen": (9, 2.6, True), "bedroom": (12, 3.2, True), "master": (18, 3.8, True),
    "office": (8, 2.6, True), "maid": (6, 2.1, True), "bath": (3.2, 1.5, False),
    "wc": (1.8, 1.0, False), "dressing": (3.5, 1.6, False), "laundry": (3.5, 1.6, False),
    "store": (1.5, 1.0, False), "corridor": (0, 1.1, False), "stair": (8, 2.3, False),
    "entrance": (4, 1.8, False), "garage": (18, 3.2, False), "lift": (1.8, 1.3, False),
}
WET = {"bath", "wc", "laundry"}
SUITE = {"bath", "dressing", "wc"}


def rmin(g):
    """Clear width: narrow side of the tightest rotated rectangle."""
    if g.is_empty:
        return 0
    c = list(g.minimum_rotated_rectangle.exterior.coords)
    return min(math.dist(c[0], c[1]), math.dist(c[1], c[2]))


def run(m, stage="design"):
    F = []

    def add(sev, code, owner, msg):
        F.append(dict(severity=sev, code=code, owner=owner, message=msg))

    site, rules = m["site"], m["site"].get("rules", {})
    fl, P = floors(m), plot(m)
    names = {r["id"]: r["name"] for f in fl for r in f["rooms"]}
    ids = [r["id"] for f in fl for r in f["rooms"]]
    for d in {i for i in ids if ids.count(i) > 1}:
        add("ERROR", "ID", "architect", f"معرّف غرفة مكرر: {d}")

    # ---- regulations
    for k in ("max_coverage", "max_far", "max_height", "max_floors"):
        if k not in rules:
            add("WARN", "REG-MISSING", "regulations-analyst", f"الاشتراط غير محدد ولم يُفحص: {k}")
    src = site.get("rule_sources", {})
    for k in list(rules) + ["setbacks"]:
        if k != "room_min" and src.get(k, {}).get("status") != "verified":
            add("WARN", "REG-ASSUMED", "regulations-analyst",
                f"«{k}» قيمة مفترضة وليست موثقة من مصدر رسمي — يلزم تأكيدها من البلدية/المطور")
    pc = site["plot"]
    if len(site.get("edges", [])) != len(pc):
        add("ERROR", "PLOT", "site-analyst", "عدد أضلاع الأرض لا يطابق عدد نقاطها")
    for i, e in enumerate(site.get("edges", [])[:len(pc)]):
        ln = LineString([pc[i], pc[(i + 1) % len(pc)]])
        for f in fl:
            d = outer(m, f).distance(ln)
            if d < e["setback"] - 0.005:
                add("ERROR", "SETBACK", "architect", f"{f['name']}: الارتداد عن {e['name']} = {d:.2f}م والمطلوب {e['setback']}م")
            for r in rooms(f, True):
                if f is not fl[0] and shape(r).distance(ln) < e["setback"] - 0.005:
                    add("WARN", "PROJECTION", "architect", f"{r['name']} يبرز داخل ارتداد {e['name']} — تأكد من السماح")
        for ft in m["facade"].get("features", []):
            g = LineString([ft["a"], ft["b"]]) if "a" in ft else shape(ft)
            if g.distance(ln) < e["setback"] - 0.005:
                add("WARN", "PROJECTION", "facade-designer", f"العنصر {ft.get('id', ft.get('kind'))} يبرز داخل ارتداد {e['name']} — تأكد من السماح")
        for c in columns(m):
            if col_shape(c).distance(ln) < e["setback"] - 0.005:
                add("WARN", "PROJECTION", "structural-engineer", f"العمود {c['id']} داخل ارتداد {e['name']}")
    for f in fl:
        if not P.contains(outer(m, f)):
            add("ERROR", "PLOT", "architect", f"{f['name']} خارج حدود الأرض")
    A = areas(m)
    for k, v, unit in (("max_coverage", A["coverage"], "نسبة البناء"), ("max_far", A["far"], "معامل البناء")):
        if k in rules and v > rules[k] + 1e-6:
            add("ERROR", "REG", "architect", f"{unit} {v:.2f} تتجاوز {rules[k]}")
    if "max_total" in rules and A["total"] > rules["max_total"] + 0.05:
        add("ERROR", "AREA", "architect", f"المساحة مع البلاكين {A['total']:.1f}م² تتجاوز حد العميل {rules['max_total']}م²")
    if "zone" in rules:
        for f in fl:
            if not shape(rules["zone"]).buffer(.01).contains(outer(m, f)):
                add("ERROR", "ZONE", "architect", f"{f['name']} خارج نطاق البناء الذي حدده العميل")
    if "max_height" in rules and floors(m):
        house = unary_union([outer(m, f) for f in floors(m)])
        top = max([top_z(m)] + [s["z1"] for s in solids(m) if s["poly"].intersection(house).area > .02])
        if top > rules["max_height"] + 1e-6:
            add("ERROR", "REG", "facade-designer", f"أعلى نقطة {top:.2f}م تتجاوز {rules['max_height']}م")
    if "max_floors" in rules and len(fl) > rules["max_floors"]:
        add("ERROR", "REG", "architect", f"عدد الطوابق {len(fl)} يتجاوز {rules['max_floors']}")

    if fl and fl[0]["z"] > 0.2:
        for r in fl[0]["rooms"]:
            if r["type"] == "garage" and not r.get("ramp"):
                add("WARN", "RAMP", "architect", f"{r['name']} أعلى من الأرض {fl[0]['z']}م — حدد حل المنحدر في الحقل ramp")

    # ---- plan
    mins = {**{k: list(v) for k, v in ROOM_MIN.items()}, **rules.get("room_min", {})}
    graph = {}

    def link(a, b):
        graph.setdefault(a, set()).add(b)
        graph.setdefault(b, set()).add(a)

    for i, f in enumerate(fl):
        rs = f["rooms"]
        if i and abs(fl[i - 1]["z"] + fl[i - 1]["h"] - f["z"]) > 0.005:
            add("ERROR", "LEVEL", "architect", f"منسوب {f['name']} لا يطابق أعلى الطابق الذي تحته")
        for a in range(len(rs)):
            for b in range(a + 1, len(rs)):
                ov = shape(rs[a]).intersection(shape(rs[b])).area
                if ov > 0.05:
                    add("ERROR", "OVERLAP", "architect", f"{f['name']}: تداخل {rs[a]['name']} مع {rs[b]['name']} ({ov:.1f}م²)")
        ind = indoor(f)
        if len(polys(ind)) > 1:
            add("WARN", "SPLIT", "architect", f"{f['name']}: الكتلة مكونة من {len(polys(ind))} أجزاء منفصلة")
        for p in polys(ind):
            for h in p.interiors:
                gap = Polygon(h).difference(unary_union([shape(r) for r in rs]))
                if 0.05 < gap.area < 6:
                    add("ERROR", "GAP", "architect", f"{f['name']}: فراغ ميت غير مستخدم {gap.area:.1f}م²")
        ops = f.get("openings", [])
        win = {}
        seen_ops = []
        for o in ops:
            ln = LineString([o["a"], o["b"]])
            edges = unary_union([shape(r).exterior for r in rooms(f)])
            if ln.difference(edges.buffer(0.03)).length > 0.05:
                add("ERROR", "OPENING", "architect", f"{f['name']}: الفتحة {o['id']} ليست على جدار")
                continue
            for q, g in seen_ops:
                if op_shape(m, f, o, 0).intersection(g).area > 0.01:
                    add("ERROR", "OPENING", "architect", f"{f['name']}: الفتحتان {o['id']} و {q} متداخلتان")
            seen_ops.append((o["id"], op_shape(m, f, o, 0)))
            z0, z1 = op_z(f, o)
            if z1 > f["z"] + f["h"] - 0.2:
                add("ERROR", "OPENING", "architect", f"{f['name']}: أعلى الفتحة {o['id']} يقطع الكمرة/السقف")
            ra, rb = op_rooms(m, f, o)
            ex = is_exterior(f, o)
            if o["kind"] in ("window", "slide") and ex:
                for r in (ra, rb):
                    if r:
                        win[r] = win.get(r, 0) + ln.length * (z1 - z0)
            if o["kind"] != "window":
                link(ra or "OUT", rb or "OUT")
                ty = {next((r["type"] for r in rs if r["id"] == k), None) for k in (ra, rb)}
                if ty & {"bath", "wc"} and ty & {"kitchen", "dining", "majlis"}:
                    add("WARN", "PRIVACY", "architect", f"{f['name']}: باب دورة مياه يفتح مباشرة على فراغ استقبال/طعام ({o['id']})")
                if ty & {"entrance"} and ty & {"bedroom", "master", "wc"}:
                    add("WARN", "PRIVACY", "architect", f"{f['name']}: المدخل يكشف فراغاً خاصاً مباشرة ({o['id']})")
                if o["kind"] == "door" and ln.length < (0.7 if ty & {"wc", "bath", "store"} else 0.85):
                    add("WARN", "DOOR", "architect", f"{f['name']}: الباب {o['id']} ضيق ({ln.length:.2f}م)")
            for w in m["structure"].get("shear_walls", []):
                if f["id"] in w.get("floors", [f["id"]]) and shape(w).intersection(ln).length > .05 and not w.get("note"):
                    add("ERROR", "SHEAR-OPENING", "structural-engineer", f"{f['name']}: الفتحة {o['id']} تقطع جدار القص {w['id']}")
            for c in columns(m, f["id"]):
                if col_shape(c).buffer(-0.02).intersects(ln):
                    add("ERROR", "COL-OPENING", "structural-engineer", f"{f['name']}: العمود {c['id']} يعترض الفتحة {o['id']}")
        for r in rs:
            g = net(m, f, r)
            if len(polys(g)) > 1:
                add("ERROR", "ROOM", "architect", f"{r['name']}: الفراغ مقسوم إلى أجزاء")
            if r["type"] in mins and not r.get("outdoor"):
                a, w, need = mins[r["type"]]
                if g.area < a - 0.05:
                    add("WARN", "SIZE", "architect", f"{f['name']}: {r['name']} مساحته {g.area:.1f}م² والحد العملي {a}م²")
                if rmin(g) < w - 0.02:
                    add("WARN", "SIZE", "architect", f"{f['name']}: {r['name']} عرضه الصافي {rmin(g):.2f}م والحد العملي {w}م")
                if need and r["id"] not in win:
                    add("ERROR", "DAYLIGHT", "architect", f"{f['name']}: {r['name']} بدون نافذة خارجية")
                elif need and win[r["id"]] < 0.1 * g.area:
                    add("WARN", "DAYLIGHT", "architect", f"{f['name']}: زجاج {r['name']} {100*win[r['id']]/g.area:.0f}% من أرضيته (أقل من 10%)")
            if r["type"] in ("bath", "wc"):
                w = bath_passage(g, r, ops)
                if w < .7:
                    add("ERROR" if w < .55 else "WARN", "BATH-CLEAR", "architect",
                        f"{f['name']}: {r['name']} الممر من الباب إلى الأجهزة {w:.2f}م فقط (المطلوب 0.70م)" if w else f"{f['name']}: {r['name']} جهاز لا يمكن الوصول إليه من الباب")
            for t in r.get("furniture", []):
                x, y, w, h = t["rect"]
                if not g.buffer(0.03).contains(box(x, y, x + w, y + h)):
                    add("WARN", "FURN", "architect", f"{f['name']}: قطعة {t['kind']} خارج حدود {r['name']} أو داخل جدار")
                for c in columns(m, f["id"]):
                    if col_shape(c).intersection(box(x, y, x + w, y + h)).area > 0.02:
                        add("WARN", "FURN", "architect", f"{f['name']}: قطعة {t['kind']} في {r['name']} تصطدم بالعمود {c['id']}")
                for o in ops:
                    if o["kind"] in ("door", "open", "slide") and box(x, y, x + w, y + h).distance(LineString([o["a"], o["b"]]).buffer(0.01).centroid) < 0.45:
                        add("WARN", "FURN", "architect", f"{f['name']}: قطعة {t['kind']} تسد الفتحة {o['id']}")
        # vertical circulation
        if i:
            below = fl[i - 1]
            for ty, lab in (("stair", "الدرج"), ("lift", "المصعد")):
                a = [r for r in rs if r["type"] == ty]
                b = [r for r in below["rooms"] if r["type"] == ty]
                hit = False
                for p in a:
                    for q in b:
                        if shape(p).intersection(shape(q)).area > 0.9 * min(shape(p).area, shape(q).area):
                            link(p["id"], q["id"])
                            hit = True
                if (a or b) and not hit:
                    add("ERROR", "VERTICAL", "architect", f"{lab} غير متطابق بين {below['name']} و {f['name']}")
            for r in rs:
                if r["type"] in WET:
                    for q in below["rooms"]:
                        if q["type"] in ("majlis", "dining", "living", "kitchen", "bedroom", "master") and \
                                shape(r).intersection(shape(q)).area > 1:
                            add("WARN", "WET", "architect", f"{r['name']} ({f['name']}) فوق {q['name']} — يلزم عزل ومسار صرف مدروس")
        for r in rs:
            if r["type"] == "stair" and r.get("stair") == "spiral" and i:
                sev, L = "WARN" if stage == "concept" else "ERROR", r.get("landing")
                if not L:
                    add(sev, "LANDING", "architect", f"{f['name']}: وصول {r['name']} بلا بسطة محددة ولا حاجز حول الفتحة (`landing`)")
                else:
                    lines = L.get("guard", {}).get("lines", [])
                    if not lines or L["guard"].get("h", 0) < 1.1 - 1e-6:
                        add(sev, "LANDING", "architect", f"{r['name']}: حاجز الفتحة العلوية غائب أو أقل من 1.10م")
                    safe = unary_union([Polygon(L["poly"]).buffer(.15)] + [LineString(q).buffer(.15) for q in lines])
                    for o in ops:
                        e = LineString([o["a"], o["b"]])
                        gap = e.difference(safe).length if o["kind"] == "open" and shape(r).buffer(.02).contains(e) else 0
                        if gap > .12:
                            add(sev, "LANDING", "architect", f"{r['name']}: {gap:.2f}م من الفتحة {o['id']} مفتوحة على سقوط بلا حاجز")
            if r["type"] == "stair" and i + 1 < len(fl):
                g = net(m, f, r)
                n = math.ceil(f["h"] / 0.175)
                w, l = sorted(dims(g))
                kind = r.get("stair", "u")
                if kind == "spiral":
                    cx, cy, R, r0, _, sw = spiral(r)
                    if not g.buffer(.03).contains(Point(cx, cy).buffer(R)):
                        add("ERROR", "STAIR", "architect", f"{r['name']}: الدرج الحلزوني يتداخل مع الجدران")
                    going = math.radians(abs(sw)) * (r0 + (R - r0) * .6) / (n - 1)
                    head = f["h"] / n * (360 / abs(sw)) * (n - 1) - .2 if abs(sw) >= 360 else 9
                    if R - r0 < .9:
                        add("WARN", "STAIR", "architect", f"{r['name']}: عرض الدرجة {R-r0:.2f}م ضيق لدرج رئيسي (0.9م فأكثر)")
                    if going < .24:
                        add("ERROR", "STAIR", "architect", f"{r['name']}: عمق النائمة على خط السير {going:.2f}م أقل من 0.24م — كبّر القطر أو زاوية الدوران")
                    if head < 2.1:
                        add("ERROR", "STAIR", "architect", f"{r['name']}: ارتفاع الرأس تحت اللفة {head:.2f}م أقل من 2.1م — قلّل زاوية الدوران")
                    continue
                need = (n / 2 - 1) * 0.28 + 1.1 if kind == "u" else (n - 1) * 0.28 + 0.9
                width = 2.2 if kind == "u" else 1.1
                if l < need - 0.05 or w < width - 0.05:
                    add("ERROR", "STAIR", "architect", f"{r['name']}: يحتاج {width:.1f}×{need:.1f}م صافي لـ {n} قائمة، والمتاح {w:.1f}×{l:.1f}م")

    def reach(skip=()):
        seen, todo = set(), ["OUT"]
        while todo:
            k = todo.pop()
            if k in seen:
                continue
            seen.add(k)
            if k not in skip:
                todo += graph.get(k, ())
        return seen

    typ = {r["id"]: r["type"] for f in fl for r in f["rooms"]}
    out = {r["id"] for f in fl for r in rooms(f, True)}
    r1 = reach()
    beds = {k for k, t in typ.items() if t in ("bedroom", "master", "maid")}
    r2 = reach(beds)
    for k in ids:
        if typ[k] == "void":
            continue
        if k not in r1:
            add("ERROR", "ACCESS", "architect", f"لا يمكن الوصول إلى {names[k]} ({k})")
        elif k not in r2 and typ[k] not in SUITE and k not in out and k not in beds:
            add("WARN", "ACCESS", "architect", f"الوصول إلى {names[k]} يمر عبر غرفة نوم")

    # ---- structure
    if fl and not columns(m):
        add("WARN" if stage == "concept" else "ERROR", "STRUCT", "structural-engineer", "لا يوجد نظام أعمدة")
    if columns(m):
        by = {c["id"]: c for c in columns(m)}
        order = [f["id"] for f in fl]
        for c in columns(m):
            low = min(order.index(k) for k in c["floors"])
            if low > 0 and not c.get("transfer"):
                add("ERROR", "COL-FLOAT", "structural-engineer", f"العمود {c['id']} يبدأ من {fl[low]['name']} بدون عمود تحته ولا حل نقل أحمال")
            idx = sorted(order.index(k) for k in c["floors"])
            if idx != list(range(idx[0], idx[-1] + 1)):
                add("ERROR", "COL-FLOAT", "structural-engineer", f"العمود {c['id']} منقطع في طابق وسطي")
            for f in fl:
                if f["id"] not in c["floors"]:
                    continue
                ext, inn = walls(m, f)
                cs = col_shape(c)
                if outer(m, f).contains(Point(c["x"], c["y"])) and cs.intersection(unary_union([ext, inn])).area < 0.25 * cs.area and not c.get("exposed"):
                    rn = next((r["name"] for r in f["rooms"] if shape(r).contains(Point(c["x"], c["y"]))), "")
                    add("WARN", "COL-ROOM", "structural-engineer", f"{f['name']}: العمود {c['id']} ظاهر وسط {rn}")
            for w in m["landscape"].get("water", []):
                if shape(w).intersects(col_shape(c)):
                    add("WARN", "COL-POOL", "structural-engineer", f"العمود {c['id']} داخل المسبح")
        for b in m["structure"].get("beams", []):
            if b["from"] not in by or b["to"] not in by:
                add("ERROR", "BEAM", "structural-engineer", f"كمرة بمرجع عمود غير موجود: {b['from']}–{b['to']}")
                continue
            p, q = by[b["from"]], by[b["to"]]
            L = math.dist((p["x"], p["y"]), (q["x"], q["y"]))
            if b["depth"] < L / 16:
                add("WARN", "SPAN", "structural-engineer", f"كمرة {b['from']}–{b['to']} بحر {L:.1f}م وعمق {b['depth']}م أقل من البحر/16 ({L/16:.2f}م)")
            if L > 9:
                add("WARN", "SPAN", "structural-engineer", f"بحر {b['from']}–{b['to']} = {L:.1f}م يحتاج نظاماً خاصاً (لاحق الشد/معدني)")
        cants = {c["floor"]: c for c in m["structure"].get("cantilevers", [])}
        for i, f in enumerate(fl):
            # the slab carried is this floor's own floor (i>0); its supports are the columns below
            if i == 0:
                continue
            sup = columns(m, fl[i - 1]["id"])
            slab = unary_union([outer(m, f)] + [shape(r) for r in rooms(f, True)])
            hull = MultiPoint([(c["x"], c["y"]) for c in sup]).convex_hull if sup else Point(0, 0)
            far = max((Point(x, y).distance(hull) for p in polys(slab) for x, y in p.exterior.coords), default=0)
            x0, y0, x1, y1 = slab.bounds
            worst = (0, None)
            x = x0
            while x <= x1:
                y = y0
                while y <= y1:
                    pt = Point(x, y)
                    if slab.contains(pt) and hull.contains(pt) and sup:
                        d = min(math.dist((x, y), (c["x"], c["y"])) for c in sup)
                        if d > worst[0]:
                            worst = (d, (round(x, 1), round(y, 1)))
                    y += 0.5
                x += 0.5
            if worst[0] > 5.5:
                add("WARN", "SPAN", "structural-engineer", f"أرضية {f['name']} عند {worst[1]} تبعد {worst[0]:.1f}م عن أقرب عمود — بحر كبير")
            if far > 1.6:
                s = cants.get(f["id"])
                if not s or not s.get("solution"):
                    add("ERROR", "CANTILEVER", "structural-engineer", f"بروز {f['name']} = {far:.2f}م بدون حل إنشائي موثق")
                elif far > s.get("length", 0) + 0.15:
                    add("ERROR", "CANTILEVER", "structural-engineer", f"بروز {f['name']} الفعلي {far:.2f}م أكبر من المدروس {s.get('length', 0)}م")
                if far > 4:
                    add("WARN", "CANTILEVER", "structural-engineer", f"بروز {far:.1f}م كبير جداً — يحتاج اعتماد مهندس إنشائي مبكر")

    # ---- landscape
    ls = m["landscape"]
    g0 = unary_union([outer(m, fl[0])] + [shape(r) for r in rooms(fl[0], True)]) if fl else Polygon()
    allb = unary_union([outer(m, f) for f in fl]) if fl else Polygon()
    for w in ls.get("water", []):
        g = shape(w)
        if not P.contains(g):
            add("ERROR", "POOL", "landscape-designer", f"{w['name']} خارج حدود الأرض")
        if g.intersects(outer(m, fl[0])):
            add("ERROR", "POOL", "landscape-designer", f"{w['name']} يتقاطع مع المبنى")
        elif w.get("kind") == "pool":
            if g.distance(outer(m, fl[0])) < 1.5:
                add("WARN", "POOL", "landscape-designer", f"{w['name']} يبعد {g.distance(outer(m, fl[0])):.2f}م فقط عن المبنى — راجع الأساسات")
            if g.distance(P.exterior) < 1.5:
                add("WARN", "POOL", "landscape-designer", f"{w['name']} يبعد {g.distance(P.exterior):.2f}م عن حد الأرض — تأكد من الاشتراط")
    species = {s["id"]: s for s in ls.get("species", [])}
    for i, n in blocked_paths(m):
        add("ERROR", "WALL-PATH", "landscape-designer", f"الجدار {i} يقطع «{n}» — افتح فيه ممراً")
    for t in ls.get("trees", []):
        pt = Point(t["x"], t["y"])
        s = species.get(t["species"])
        if not s:
            add("ERROR", "TREE", "landscape-designer", f"نوع غير معرّف في قائمة النباتات: {t['species']}")
            continue
        if not P.contains(pt) or allb.contains(pt):
            add("ERROR", "TREE", "landscape-designer", f"{s['name']} عند ({t['x']},{t['y']}) خارج الأرض أو داخل المبنى")
        elif pt.distance(allb) < max(1.0, 0.35 * canopy(t, s)) - 0.01:
            add("WARN", "TREE", "landscape-designer", f"{s['name']} عند ({t['x']},{t['y']}) قريبة من المبنى {pt.distance(allb):.1f}م (التاج {canopy(t, s)}م)")
        for w in ls.get("water", []):
            if shape(w).distance(pt) < 0.3:
                add("ERROR", "TREE", "landscape-designer", f"{s['name']} داخل/على حافة {w['name']}")
            elif w.get("kind") == "pool" and shape(w).distance(pt) < canopy(t, s) / 2 and s.get("litter", "medium") != "low":
                add("WARN", "TREE", "landscape-designer", f"{s['name']} تتساقط أوراقها فوق {w['name']}")
        for k in ("paving",):
            if any(shape(q).contains(pt) for q in ls.get(k, [])) and not t.get("planter"):
                add("WARN", "TREE", "landscape-designer", f"{s['name']} عند ({t['x']},{t['y']}) وسط أرضية صلبة بدون حوض")
    for key in ("paving", "lawn", "beds"):
        for q in ls.get(key, []):
            if shape(q).difference(P.buffer(0.01)).area > 0.05:
                add("ERROR", "LAND", "landscape-designer", f"{q.get('name', key)} يتجاوز حدود الأرض")

    # ---- facade
    mats = {**DEFAULT_MATS, **{k: 1 for k in m["facade"].get("materials", {})}}
    used = {s["mat"] for s in solids(m) + site_solids(m)}
    for k in used - set(mats):
        add("ERROR", "MATERIAL", "facade-designer", f"خامة مستخدمة وغير معرّفة: {k}")
    ss = solids(m)
    for c in m["facade"].get("cameras", []):
        ex, ey, ez = c["eye"]
        if any(s["poly"].contains(Point(ex, ey)) and s["z0"] <= ez <= s["z1"] for s in ss) or \
                any(outer(m, f).contains(Point(ex, ey)) and f["z"] <= ez <= f["z"] + f["h"] for f in fl):
            if not c.get("interior"):
                add("ERROR", "CAMERA", "visualizer", f"الكاميرا {c['id']} داخل المبنى")
        for t in ls.get("trees", []):
            s = species.get(t["species"])
            if s and math.dist((ex, ey), (t["x"], t["y"])) < t.get("young", canopy(t, s)) / 2 + .3 and ez < s["height"] + 1:
                add("WARN", "CAMERA", "visualizer", f"الكاميرا {c['id']} داخل تاج شجرة {s['name']}")

    # ---- sun, wind and the client's own orientation rules
    import climate
    for sev, code, msg in climate.client_rules(m):
        add(sev, code, "architect", msg)
    for code, msg in climate.findings(m) if m["site"].get("lat") is not None else []:
        add("WARN", code, "architect", msg)

    # ---- outputs belong to this exact model
    if stage == "final":
        h = model_hash(m)
        for lab, p in (("المخططات", "drawings/manifest.json"), ("النموذج ثلاثي الأبعاد", "renders/base/manifest.json"),
                       ("الرندرات", "renders/renders.json")):
            fp = m["dir"] / p
            if not fp.exists():
                add("WARN" if "base" in p else "ERROR", "STALE", "visualizer", f"{lab} غير موجودة ({p})")
                continue
            d = json.loads(fp.read_text("utf-8"))
            items = d if isinstance(d, list) else [d]
            for it in items:
                if it.get("model_hash") != h:
                    add("ERROR", "STALE", "visualizer", f"{lab} من نسخة قديمة من النموذج: {it.get('file', p)}")
                if "file" in it and it.get("review") != "pass":
                    add("ERROR", "RENDER-REVIEW", "design-reviewer", f"الرندر {it['file']} لم يجتز مطابقة النموذج")
    # identical findings arise when several elements trip the same rule
    uniq = []
    for f in F:
        if f not in uniq:
            uniq.append(f)
    rank = {"ERROR": 0, "WARN": 1}
    return sorted(uniq, key=lambda f: rank[f["severity"]])
