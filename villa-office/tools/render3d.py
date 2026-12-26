"""Blender (bpy) scene built from the same solids as the drawings, rendered with Cycles on CPU.

The sun comes from the site's coordinates and the camera's date and time.
Moods: day, golden, dusk (blue hour), night, overcast.
"""
import json, math, random, sys
from pathlib import Path
import bpy
from mathutils import Euler, Vector
from shapely import constrained_delaunay_triangles
from vlib import *

FURN_H = {"bed": .55, "sofa": .45, "table": .75, "counter": .9, "island": .9, "wardrobe": 2.4, "desk": .75,
          "hob": .92, "basin": .85, "sink": .9, "wc": .42, "tub": .55, "shower": .05, "rug": .02, "tv": .5, "car": 1.35, "plant": 1.2,
          "fridge": 1.9, "oven": .9, "washer": .86, "dryer": .86, "shaft": 2.8}


def lin(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in v] + [1]


def material(name, hexc, rough=.8, kind=None):
    mt = bpy.data.materials.new(name)
    mt.use_nodes = True
    nt = mt.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(hexc)
    b.inputs["Roughness"].default_value = rough
    if kind in ("glass", "guard"):
        # thin architectural pane: mirror-like at grazing angles, clear head-on
        gl, tr, mx, fr = (nt.nodes.new(k) for k in ("ShaderNodeBsdfGlossy", "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeFresnel"))
        gl.inputs["Roughness"].default_value = .01
        tr.inputs["Color"].default_value = (.72, .8, .8, 1) if kind == "glass" else (.9, .95, .95, 1)
        fr.inputs["IOR"].default_value = 1.7
        nt.links.new(fr.outputs[0], mx.inputs[0])
        nt.links.new(tr.outputs[0], mx.inputs[1])
        nt.links.new(gl.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    elif kind == "water":
        b.inputs["Roughness"].default_value = .03
        nz, bp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
        nz.inputs["Scale"].default_value = 2.5
        bp.inputs["Strength"].default_value = .12
        nt.links.new(nz.outputs[0], bp.inputs["Height"])
        nt.links.new(bp.outputs[0], b.inputs["Normal"])
    elif kind == "green":
        nz, rp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
        nz.inputs["Scale"].default_value = 6
        c = lin(hexc)
        rp.color_ramp.elements[0].color = [v * .55 for v in c[:3]] + [1]
        rp.color_ramp.elements[1].color = [min(1, v * 1.35) for v in c[:3]] + [1]
        nt.links.new(nz.outputs[0], rp.inputs[0])
        nt.links.new(rp.outputs[0], b.inputs["Base Color"])
    return mt


def mesh(name, V, Fc, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], Fc)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    return ob


def prism(V, Fc, poly, z0, z1):
    for t in constrained_delaunay_triangles(poly).geoms:
        c = list(t.exterior.coords)[:3]
        if not t.exterior.is_ccw:
            c.reverse()
        n = len(V)
        V += [(x, y, z0) for x, y in c] + [(x, y, z1) for x, y in c]
        Fc += [(n + 2, n + 1, n), (n + 3, n + 4, n + 5)]
    for j, ring in enumerate([poly.exterior, *poly.interiors]):
        c = list(ring.coords)
        if ring.is_ccw == (j > 0):
            c.reverse()
        for a, b in zip(c, c[1:]):
            n = len(V)
            V += [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]
            Fc.append((n, n + 1, n + 2, n + 3))


def trees(m):
    rnd = random.Random(7)
    trunk = material("trunk", "#7a6248", .95)
    sp = {s["id"]: s for s in m["landscape"].get("species", [])}
    made = {}
    for t in m["landscape"].get("trees", []) + m["landscape"].get("context_trees", []):
        s = sp[t["species"]]
        key = (s["id"], rnd.randrange(3))
        grow = t.get("young", canopy(t, s)) / s["canopy"]
        if key in made:  # instances share mesh data, so an orchard stays light
            for src in made[key]:
                o = src.copy()
                o.location = (t["x"], t["y"], 0)
                o.rotation_euler.z, o.scale = rnd.uniform(0, 6.28), (grow, grow, .55 + .45 * grow)
                bpy.context.collection.objects.link(o)
            continue
        H, R = s["height"] * rnd.uniform(.92, 1.08), s["canopy"] / 2
        place, t = t, dict(t, x=0, y=0)
        leaf = bpy.data.materials.get("leaf_" + s["id"]) or material("leaf_" + s["id"], s.get("color", "#7f9a5a"), .7, "green")
        palm = s.get("form") == "palm"
        th = H * (.82 if palm else .5)
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=.2 if palm else .14, radius2=.14 if palm else .07, depth=th, location=(0, 0, th / 2))
        stem = bpy.context.object
        stem.data.transform(stem.matrix_basis)
        stem.matrix_basis.identity()
        stem.data.materials.append(trunk)
        V, Fc = [], []
        if palm:
            for i in range(34):
                a, up = 2 * math.pi * i * .382, .95 - 1.25 * i / 34
                prev = None
                for k in range(9):
                    q = k / 8
                    r, z = R * q, th + R * (up * q - 1.05 * q * q) + .1
                    w = .32 * math.sin(math.pi * min(1, q * .9 + .08)) * R / 2.5
                    c = Vector((t["x"] + r * math.cos(a), t["y"] + r * math.sin(a), z))
                    sd = Vector((-math.sin(a), math.cos(a), 0)) * w
                    n = len(V)
                    V += [tuple(c - sd - Vector((0, 0, w * .6))), tuple(c), tuple(c + sd - Vector((0, 0, w * .6)))]
                    if prev is not None:
                        Fc += [(prev, prev + 1, n + 1, n), (prev + 1, prev + 2, n + 2, n + 1)]
                    prev = n
        else:
            for i in range(6500):  # leaf cards spread through an ellipsoid shell
                u, v, q = rnd.uniform(-1, 1), rnd.uniform(0, 2 * math.pi), rnd.uniform(.55, 1) * (1 + .18 * math.sin(5 * i))
                h = math.sqrt(1 - u * u)
                c = Vector((t["x"] + R * q * h * math.cos(v), t["y"] + R * q * h * math.sin(v), H * .68 + H * .32 * q * u))
                e = Euler([rnd.uniform(0, 6.28) for _ in range(3)])
                z = R * .055
                n = len(V)
                for p in ((-z, -z, 0), (z, -z, 0), (z, z, 0), (-z, z, 0)):
                    o = Vector(p)
                    o.rotate(e)
                    V.append(tuple(c + o))
                Fc.append((n, n + 1, n + 2, n + 3))
        made[key] = (stem, mesh("tree", V, Fc, leaf))
        for o in made[key]:
            o.location, o.scale = (place["x"], place["y"], 0), (grow, grow, .55 + .45 * grow)


def build(m):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.world = bpy.data.worlds.new("w")
    items = solids(m) + site_solids(m)
    for f in floors(m):
        for r in f["rooms"]:
            for t in r.get("furniture", []):
                if t.get("plan_only"):
                    continue
                x, y, w, h = t["rect"]
                items.append(dict(poly=box(x, y, x + w, y + h), z0=f["z"], z1=f["z"] + FURN_H.get(t["kind"], .8), mat="_furn", tag="furn"))
    P, pc = plot(m), m["site"]["plot"]
    big = P.buffer(90, **MITRE).difference(P)
    for i, e in enumerate(m["site"]["edges"]):
        if e.get("type") == "street":
            a, b = Vector(pc[i]), Vector(pc[(i + 1) % len(pc)])
            u = (b - a).normalized() * 90
            strip = LineString([a - u, b + u]).buffer(e.get("road_width", 8), cap_style="flat").difference(P)
            items += [dict(poly=p, z0=-.5, z1=-.08, mat="road", tag="context") for p in polys(strip.intersection(big))]
            big = big.difference(strip)
    items += [dict(poly=p, z0=-.5, z1=-.02, mat=m["landscape"].get("context_mat", "ground"), tag="context") for p in polys(big)]
    items += [dict(poly=shape(n), z0=0, z1=n.get("h", 4), mat=n.get("mat", "boundary"), tag="context") for n in m["site"].get("neighbours", [])]
    custom = m["facade"].get("materials", {})
    G = {}
    for s in items:
        G.setdefault((s["mat"], s["tag"] in ("glass", "guard")), []).append(s)
    for (mat, _), ss in G.items():
        c = custom.get(mat, {})
        kind = mat if mat in ("glass", "guard", "water") else "green" if mat in ("lawn", "bed") else None
        mt = material(mat, c.get("color") or DEFAULT_MATS.get(mat, "#b8a48a"), c.get("rough", .8), kind)
        V, Fc = [], []
        for s in ss:
            prism(V, Fc, s["poly"], s["z0"], s["z1"])
        mesh(mat, V, Fc, mt)
    trees(m)


def light(m, cam):
    """World and sun for one camera; returns the solar altitude used."""
    sc = bpy.context.scene
    mo, da = (int(v) for v in cam.get("date", "03-21").split("-"))
    hh = cam.get("time", 16)
    alt, az = sun(m["site"]["lat"], m["site"]["lon"], local(m, mo, da, hh))
    mood = cam.get("mood", "day")
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(o)
    w = sc.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    bg, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs[0], out.inputs[0])
    # simple vertical gradient sky: horizon colour to zenith colour
    sky = {"day": ("#dfe9f0", "#6d9fce", 1.0), "golden": ("#f6d3a4", "#7fa3c6", .75), "dusk": ("#e39a6c", "#27416e", .8),
           "night": ("#1d2a44", "#070b16", .25), "overcast": ("#e6e8e9", "#b4bcc2", 1.15)}[mood]
    co, sx, mr, mx = (nt.nodes.new(k) for k in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMath", "ShaderNodeValToRGB"))
    mr.operation = "MAXIMUM"
    mr.inputs[1].default_value = 0
    mx.color_ramp.elements[0].color, mx.color_ramp.elements[1].color = lin(sky[0]), lin(sky[1])
    mx.color_ramp.elements[1].position = .55
    nt.links.new(co.outputs["Generated"], sx.inputs[0])
    nt.links.new(sx.outputs["Z"], mr.inputs[0])
    nt.links.new(mr.outputs[0], mx.inputs[0])
    nt.links.new(mx.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = sky[2]
    if mood in ("day", "golden") and alt > 1:
        dx, dy = plan_dir(m, az)
        L = bpy.data.lights.new("sun", "SUN")
        L.energy, L.angle = (3.6, .009) if mood == "day" else (3.2, .02)
        L.color = (1, .95, .88) if mood == "day" else (1, .74, .48)
        o = bpy.data.objects.new("sun", L)
        a = math.radians(alt)
        o.rotation_euler = Vector((-dx * math.cos(a), -dy * math.cos(a), -math.sin(a))).to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(o)
    e = {"day": 0, "overcast": 40, "golden": 60, "dusk": 130, "night": 150}[mood]
    if e:
        for f in floors(m):
            for r in rooms(f):
                g = net(m, f, r)
                if g.area < 3 or r["type"] in ("garage", "void"):
                    continue
                L = bpy.data.lights.new("room", "AREA")
                L.energy, L.size, L.color = e * max(1, g.area / 18), min(3, g.area ** .5 * .6), (1, .78, .52)
                o = bpy.data.objects.new("room", L)
                c = g.representative_point()
                o.location = (c.x, c.y, f["z"] + f["h"] - SLAB - .1)
                bpy.context.collection.objects.link(o)
        if mood in ("dusk", "night"):
            near = outer(m, floors(m)[0]).buffer(32)
            for t in m["landscape"].get("trees", []):
                if not near.contains(Point(t["x"], t["y"])):
                    continue
                L = bpy.data.lights.new("up", "SPOT")
                L.energy, L.color, L.spot_size = 90, (1, .8, .55), 1.0
                o = bpy.data.objects.new("up", L)
                o.location, o.rotation_euler = (t["x"] + .5, t["y"], .15), (math.pi, .1, 0)
                bpy.context.collection.objects.link(o)
    sc.view_settings.exposure = cam.get("exposure", {"day": -.1, "golden": .15, "dusk": .6, "night": 1.1, "overcast": 0}[mood])
    return alt


def shoot(m, only=None, size=(1600, 900), samples=64):
    build(m)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", samples, True
    sc.cycles.use_adaptive_sampling, sc.cycles.adaptive_threshold = True, .05
    sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = 6, 16
    sc.render.resolution_x, sc.render.resolution_y = size
    out = m["dir"] / "renders" / "base"
    out.mkdir(parents=True, exist_ok=True)
    cams = [c for c in m["facade"].get("cameras", []) if not only or c["id"] in only]
    if not cams:
        sys.exit("لا توجد كاميرات مطابقة في facade.json")
    done, h = [], model_hash(m)
    mf = out / "manifest.json"
    if mf.exists():
        done = [d for d in json.loads(mf.read_text("utf-8")) if d["model_hash"] == h and d["camera"] not in {c["id"] for c in cams}]
    for c in cams:
        alt = light(m, c)
        if c.get("mood", "day") in ("day", "golden") and alt < 1:
            sys.exit(f"{c['id']}: الشمس تحت الأفق في هذا الوقت ({alt:.1f}°)")
        cd = bpy.data.cameras.new(c["id"])
        cd.lens = c.get("lens", 26)
        cd.clip_end = 500
        o = bpy.data.objects.new(c["id"], cd)
        eye, d = Vector(c["eye"]), Vector(c["target"]) - Vector(c["eye"])
        flat = math.hypot(d.x, d.y)
        if abs(d.z) < .6 * flat and not c.get("tilt"):
            # architectural shift lens: camera stays level so verticals stay vertical
            cd.shift_y = d.z / flat * cd.lens / cd.sensor_width
            d.z = 0
        o.location, o.rotation_euler = eye, d.to_track_quat("-Z", "Y").to_euler()
        bpy.context.collection.objects.link(o)
        sc.camera = o
        sc.render.filepath = str(out / f"{c['id']}.png")
        bpy.ops.render.render(write_still=True)
        done.append(dict(camera=c["id"], name=c["name"], path=f"renders/base/{c['id']}.png", model_hash=h,
                         sun_altitude=round(alt, 1), mood=c.get("mood", "day")))
        mf.write_text(json.dumps(done, ensure_ascii=False, indent=1), "utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(out.resolve() / "scene.blend"), compress=True)
    return done
