#!/usr/bin/env python3
"""Break the example villa on purpose and confirm the checker notices."""
import copy, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import check, draw, vlib

base = vlib.load(Path(__file__).resolve().parents[1] / "projects" / "_example")


def codes(edit, stage="design"):
    m = copy.deepcopy(base)
    edit(m)
    return {f["code"] for f in check.run(m, stage) if f["severity"] == "ERROR"}


room = lambda m, i: next(r for f in m["plan"]["floors"] for r in f["rooms"] if r["id"] == i)
op = lambda m, i: next(o for f in m["plan"]["floors"] for o in f["openings"] if o["id"] == i)
col = lambda m, i: next(c for c in m["structure"]["columns"] if c["id"] == i)


def drop(m, i):
    for f in m["plan"]["floors"]:
        f["openings"] = [o for o in f["openings"] if o["id"] != i]


def narrow_bath(m):
    """Fill the middle of the first bathroom, leaving slits around the fixture."""
    r = next(r for f in m["plan"]["floors"] for r in f["rooms"] if r["type"] == "bath" and "rect" in r)
    x, y, w, h = r["rect"]
    r["furniture"] = [dict(kind="tub", rect=[x + .55, y + .55, w - 1.1, h - 1.1])]


CASES = {
    None: lambda m: None,
    "SETBACK": lambda m: m["site"]["edges"][0].update(setback=6),
    "REG": lambda m: m["site"]["rules"].update(max_height=8),
    "OVERLAP": lambda m: room(m, "majlis").update(rect=[12, 5, 8.8, 5.4]),
    "DAYLIGHT": lambda m: drop(m, "Fw3"),
    "ACCESS": lambda m: drop(m, "Fd4"),
    "OPENING": lambda m: op(m, "w1").update(a=[14.2, 5.6], b=[19.6, 5.6]),
    "VERTICAL": lambda m: room(m, "stairF").update(type="store"),
    "STAIR": lambda m: room(m, "stair").update(rect=[3.2, 11.4, 6.2, 2.0]),
    "COL-FLOAT": lambda m: col(m, "C6").update(floors=["F"]),
    "COL-OPENING": lambda m: col(m, "C3").update(x=15),
    "CANTILEVER": lambda m: m["structure"].update(cantilevers=[]),
    "POOL": lambda m: m["landscape"]["water"][0].update(rect=[11, 17, 9, 3]),
    "TREE": lambda m: m["landscape"]["trees"][0].update(x=12, y=25),
    "MATERIAL": lambda m: m["facade"]["features"][0].update(mat="marble"),
    "SHEAR-OPENING": lambda m: m["structure"].update(shear_walls=[dict(id="X", rect=[o["a"][0], o["a"][1] - .1, 1, .2], floors=["G"]) for o in m["plan"]["floors"][0]["openings"]]),
    "WALL-PATH": lambda m: (m["landscape"]["paving"].append({"name": "درب", "rect": [1, 1, 1.2, 4], "mat": "paving"}),
                            m["facade"].setdefault("features", []).append({"id": "low", "kind": "box", "rect": [0.5, 3, 3, .4], "z0": 0, "z1": .45, "mat": "stone"})),
    "LANDING": lambda m: room(m, "stairF").update(stair="spiral"),
    "BATH-CLEAR": lambda m: narrow_bath(m),
    "WET-SIDE": lambda m: m["site"]["rules"].update(wet_avoid=["north", "east", "south", "west"]),
    "ROOM-MIN": lambda m: m["site"]["rules"].update(client_min=dict(majlis=dict(area=90, width=4))),
    "WINDOW-SIDE": lambda m: m["site"]["rules"].update(window_prefer=dict(side="west", share=1)),
    "CAMERA": lambda m: m["facade"]["cameras"][0].update(eye=[12, 15, 1.7]),
}
bad = []
for want, edit in CASES.items():
    got = codes(edit)
    ok = (not got) if want is None else want in got
    print("ok  " if ok else "FAIL", want or "clean example", "" if ok else sorted(got))
    ok or bad.append(want)

# Dubai solstices: noon altitude is 90 - |lat - declination|
for (mo, dec) in ((6, 23.44), (12, -23.44)):
    best = max(vlib.sun(25.1, 55.2, vlib.local(base, mo, 21, 12 + k / 60))[0] for k in range(60))
    ok = math.isclose(best, 90 - abs(25.1 - dec), abs_tol=.1)
    print("ok  " if ok else "FAIL", f"sun month {mo}: {best:.2f}")
    ok or bad.append("sun")
# every exterior opening must show up in the elevation it faces
for sd in vlib.SIDES:
    glass = [x for x in draw.faces(base, sd, vlib.solids(base)) if x[3] in ("glass", "door")]
    n = 0
    (nx, ny), _ = vlib.SIDES[sd]
    for f in vlib.floors(base):
        for o in f["openings"]:
            if o["kind"] != "open" and vlib.is_exterior(f, o):
                dx, dy = o["b"][0] - o["a"][0], o["b"][1] - o["a"][1]
                if abs(dx * nx + dy * ny) < 1e-6:
                    L = math.dist(o["a"], o["b"])
                    z0, z1 = vlib.op_z(f, o)
                    hit = any(abs((b.bounds[2] - b.bounds[0]) - L) < .01 and abs(b.bounds[1] - z0) < .01 and abs(b.bounds[3] - z1) < .01 for _, b, *_ in glass)
                    n += 1
                    if not hit:
                        bad.append(o["id"])
    print("ok  " if not bad else "FAIL", f"elevation {sd}: {n} openings")
# float noise between neighbouring rooms must not create walls inside the house
for f in vlib.floors(base):
    core = vlib.outer(base, f).buffer(-.3, **vlib.MITRE)
    stray = [s for s in vlib.solids(base) if s["tag"] == "wall" and s["z0"] >= f["z"] and s["z1"] <= f["z"] + f["h"] and s["poly"].intersection(core).area > .001]
    print("FAIL" if stray else "ok  ", "no stray walls", f["id"])
    stray and bad.append("stray")
sys.exit(1 if bad else 0)
