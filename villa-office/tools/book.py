"""A3 landscape PDF booklet assembled from the model, drawings, renders and book.json texts."""
import base64, json, re, subprocess, sys
from html import escape as E
from PIL import Image
from vlib import *

HERE = Path(__file__).resolve().parent
RULES = {"max_coverage": ("نسبة البناء", "%"), "max_far": ("معامل البناء FAR", ""), "max_height": ("الارتفاع الأقصى", "م"), "max_floors": ("عدد الطوابق", ""), "max_total": ("المساحة مع البلاكين", "")}


def font_css():
    out = []
    for fam, slug, ws in (("IBM Plex Sans Arabic", "ibm-plex-sans-arabic", (400, 600)), ("El Messiri", "el-messiri", (600,))):
        for w in ws:
            for sub, rng in (("arabic", "U+0600-06FF,U+0750-077F,U+200C-200E,U+FB50-FDFF,U+FE70-FEFC"), ("latin", "U+0000-00FF,U+2000-200B,U+200F-206F,U+2212,U+00D7")):
                b = base64.b64encode((HERE / "fonts" / f"{slug}-{sub}-{w}-normal.woff2").read_bytes()).decode()
                out.append(f"@font-face{{font-family:'{fam}';font-weight:{w};src:url(data:font/woff2;base64,{b});unicode-range:{rng}}}")
    return "".join(out)


CSS = """
@page{size:420mm 297mm;margin:0}*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'IBM Plex Sans Arabic';color:#22201d;font-size:12.5pt;line-height:1.75;-webkit-print-color-adjust:exact}
.p{width:420mm;height:297mm;position:relative;overflow:hidden;break-after:page;background:#fbfaf7;padding:20mm 22mm 22mm}
.p:last-child{break-after:auto}
h1,h2{font-family:'El Messiri';font-weight:600;line-height:1.35}h2{font-size:27pt;margin-bottom:6mm}
h3{font-size:13pt;font-weight:600;margin:5mm 0 1.5mm}
.ft{position:absolute;bottom:9mm;right:22mm;left:22mm;display:flex;justify-content:space-between;font-size:9pt;color:#7a7268}
.g{display:grid;gap:14mm;height:228mm}.t{grid-template-columns:96mm 1fr}.d{min-height:0;min-width:0;display:flex;align-items:center;justify-content:center;overflow:hidden}
.d svg,.d img{max-width:100%;max-height:100%;width:100%;height:100%;object-fit:contain}
ul{padding-right:5mm}li{margin-bottom:1.6mm}table{border-collapse:collapse;width:100%;font-size:11pt}
td,th{padding:1.7mm 2mm;border-bottom:.3mm solid #ddd6ca;text-align:right}th{font-weight:600;border-color:#22201d}
.n{font-variant-numeric:tabular-nums;white-space:nowrap}.full{padding:0;background:#111}.full>img{width:100%;height:100%;object-fit:cover}.contain>img{object-fit:contain}
.cap{position:absolute;right:22mm;bottom:12mm;color:#fff;font-size:12pt;text-shadow:0 0 3mm #000a}
.big{font-family:'El Messiri';font-size:25pt;line-height:1.2}.warn{color:#a53f28}.sw{display:grid;grid-template-columns:repeat(4,1fr);gap:8mm}
.sw i{display:block;height:58mm;margin-bottom:3mm;border:.2mm solid #0002}
.cv{padding:0;color:var(--ink)}.cv h1{font-size:74pt;line-height:1.15}.cv .en{text-align:right;font-size:20pt;direction:ltr;letter-spacing:.04em}
.cv .meta{font-size:12pt}
.full::after{content:"";position:absolute;inset:auto 0 0 0;height:62mm;background:linear-gradient(0deg,#000b,#0000)}
.cap{z-index:1;left:22mm;text-shadow:none}
.contain{background:#2d2a27}.contain::after{display:none}.contain .cap{left:auto;right:8mm;width:44mm;font-size:11pt}
"""


def build(m):
    d = m["dir"]
    h = model_hash(m)
    bf = d / "book.json"
    B = json.loads(bf.read_text("utf-8")) if bf.exists() else {}
    man = d / "drawings" / "manifest.json"
    if not man.exists() or json.loads(man.read_text("utf-8"))["model_hash"] != h:
        sys.exit("المخططات قديمة أو غير موجودة — شغّل: villa.py draw")
    rf = d / "renders" / "renders.json"
    R = json.loads(rf.read_text("utf-8")) if rf.exists() else []
    good = [r for r in R if r.get("model_hash") == h and r.get("review") == "pass"]
    for r in R:
        if r not in good:
            print(f"استُبعد الرندر {r['file']}: قديم أو لم يجتز المراجعة", file=sys.stderr)
    pj, A = m["plan"]["project"], areas(m)
    pages = []
    name = B.get("name") or pj["name_ar"]

    def page(body, cls=""):
        ft = "" if cls else f'<div class="ft"><span>{E(name)}</span><span class="n">{len(pages)+1}</span></div>'
        pages.append(f'<section class="p {cls}">{body}{ft}</section>')

    def svg(n):
        return f'<div class="d">{(d / "drawings" / f"{n}.svg").read_text("utf-8")}</div>'

    def txt(k, title):
        b = B.get(k, {})
        if isinstance(b, str):
            b = {"text": b}
        return f'<div><h2>{E(b.get("title", title))}</h2>' + "".join(f"<p>{E(x)}</p>" for x in b.get("text", "").split("\n") if x) + \
            ("<h3></h3><ul>" + "".join(f"<li>{E(x)}</li>" for x in b["points"]) + "</ul>" if b.get("points") else "")

    def img(r):
        return f'<img src="{E(r)}">'

    # ---- cover
    if (d / "cover.html").exists():
        used = re.findall(r'(?:src="|url\(["\']?)(renders/[^"\')]+)', (d / "cover.html").read_text("utf-8"))
    else:
        used = [B.get("cover", {}).get("image")]
    for u in used:
        if u and u.startswith("renders/") and u not in [r["file"] for r in good]:
            sys.exit(f"صورة الغلاف {u} قديمة أو لم تجتز المراجعة")
    c = B.get("cover", {})
    if (d / "cover.html").exists():
        pages.append(f'<section class="p cv" style="padding:0">{(d / "cover.html").read_text("utf-8")}</section>')
    else:
        im = c.get("image") or (good[0]["file"] if good else None)
        bg, ink, ac = c.get("bg", "#efe9df"), c.get("ink", "#22201d"), c.get("accent", "#a5583a")
        ttl = f'<h1>{E(name)}</h1><div class="en">{E(pj.get("name_en", ""))}</div>'
        meta = f'<div class="meta">{E(c.get("subtitle", "تصميم معماري أولي"))}<br>{E(c.get("place", m["site"].get("location", "")))} — {E(str(c.get("year", "")))}</div>'
        lay = c.get("layout", "split") if im else "plain"
        pic = f'<img src="{E(im)}" style="width:100%;height:100%;object-fit:cover;object-position:{c.get("focus", "center")}">' if im else ""
        if lay == "full":
            top = c.get("title_pos", "top") == "top"
            body = (f'<div style="position:absolute;inset:0">{pic}</div><div style="position:absolute;inset:0;background:linear-gradient({"180deg" if top else "0deg"},{c.get("shade", "#0009")},#0000 48%)"></div>'
                    f'<div style="position:absolute;{"top:22mm" if top else "bottom:22mm"};right:26mm;left:26mm;display:flex;justify-content:space-between;align-items:flex-end;color:#fff"><div>{ttl}</div>{meta}</div>')
        elif lay == "frame":
            body = (f'<div style="position:absolute;inset:18mm 18mm 78mm">{pic}</div><div style="position:absolute;bottom:18mm;right:18mm;left:18mm;height:50mm;display:flex;'
                    f'justify-content:space-between;align-items:flex-end"><div>{ttl}</div>{meta}</div>')
        else:
            body = (f'<div style="position:absolute;top:0;bottom:0;left:0;width:276mm">{pic}</div><div style="position:absolute;top:0;bottom:0;right:0;width:144mm;padding:26mm 20mm;'
                    f'display:flex;flex-direction:column;justify-content:space-between"><div style="width:22mm;height:3mm;background:{ac}"></div><div>{ttl}</div>{meta}</div>')
        pages.append(f'<section class="p cv" style="background:{bg};--ink:{ink}">{body}</section>')

    # ---- concept
    F = floors(m)
    facts = [("مساحة الأرض", f"{A['plot']:.0f} م²"), ("مساحة البناء", f"{A['gross']:.0f} م²"), ("نسبة البناء", f"{A['coverage']*100:.{0 if A['coverage'] >= .1 else 1}f}%"),
             ("الطوابق", str(len(F))), ("غرف النوم", str(sum(r["type"] in ("bedroom", "master") for f in F for r in f["rooms"])))]
    tb = "<table>" + "".join(f'<tr><td>{a}</td><td class="big n">{b}</td></tr>' for a, b in facts) + "</table>"
    hero = next((r["file"] for r in good if r.get("role") == "concept"), good[0]["file"] if good else None)
    page(f'<div class="g t">{txt("concept", "الفكرة")}<div style="height:6mm"></div>{tb}</div>' + (f'<div class="d">{img(hero)}</div>' if hero else svg("02-site")) + "</div>")
    page(f'<div class="g t">{txt("site", "تحليل الموقع")}</div>{svg("01-sun-path")}</div>')
    page(f'<div class="g t">{txt("shadows", "دراسة الظلال")}<p style="font-size:9.5pt;color:#7a7268">ظل كتلة الفيلا فقط، بدون الأشجار والسور والجيران.</p></div>{svg("50-shadows")}</div>')

    # ---- regulations
    ru, src = m["site"].get("rules", {}), m["site"].get("rule_sources", {})
    act = {"max_coverage": A["coverage"], "max_far": A["far"], "max_height": high_z(m), "max_floors": len(F), "max_total": A["total"]}
    ov = B.get("sources", {})
    ssrc = lambda k: ov.get(k) or src.get(k, {}).get("source", "")
    st = lambda k: "طلب العميل" if src.get(k, {}).get("source", "").startswith("طلب العميل") else "موثق" if src.get(k, {}).get("status") == "verified" else '<span class="warn">مفترض — يلزم تأكيده</span>'
    fm = lambda k, v: f"{v*100:.{0 if v >= .1 else 1}f}%" if k == "max_coverage" else f"{v:.{2 if v >= .1 else 4}f}" if k == "max_far" else f"{v:.0f} م²" if k == "max_total" else f"{v:.2f} م" if k == "max_height" else str(v)
    rows = "".join(f'<tr><td>{RULES[k][0]}</td><td class="n">{fm(k, ru[k])}</td><td class="n">{fm(k, act[k])}</td><td>{st(k)}</td><td>{E(ssrc(k))}</td></tr>' for k in RULES if k in ru)
    pc = m["site"]["plot"]
    for i, e in enumerate(m["site"]["edges"]):
        ln = LineString([pc[i], pc[(i + 1) % len(pc)]])
        rows += f'<tr><td>ارتداد {E(e["name"])}</td><td class="n">{e["setback"]:.2f} م</td><td class="n">{min(outer(m, f).distance(ln) for f in F):.2f} م</td><td>{st("setbacks")}</td><td>{E(ssrc("setbacks"))}</td></tr>'
    page(f'<div class="g t">{txt("regulations", "الاشتراطات")}</div><div><table><tr><th>البند</th><th>الحد</th><th>المصمم</th><th>الحالة</th><th>المصدر</th></tr>{rows}</table></div></div>')

    # ---- drawings
    if (d / "drawings" / "03-site-villa.svg").exists():
        page(f'<h2>الموقع العام</h2><div class="g" style="height:216mm">{svg("02-site")}</div>')
        page(f'<div class="g t">{txt("masterplan", "الفيلا وحديقتها")}</div>{svg("03-site-villa")}</div>')
    else:
        page(f'<div class="g t">{txt("masterplan", "الموقع العام")}</div>{svg("02-site")}</div>')
    pt = B.get("plans", {})
    for i, f in enumerate(F):
        fa = A["floors"][i]
        note = f'<h2>{E(f["name"])}</h2><p>{E(pt.get(f["id"], ""))}</p><h3>المساحات</h3><table>' + "".join(
            f'<tr><td>{E(r["name"])}</td><td class="n">{r["area"]:.1f} م²</td></tr>' for r in fa["rooms"] if r["type"] != "void") + \
            f'<tr><th>إجمالي البناء المغلق</th><th class="n">{fa["gross"]:.1f} م²</th></tr></table>'
        page(f'<div class="g t"><div style="line-height:1.5">{note}</div>{svg(f"1{i}-plan-{f["id"]}")}</div>')
    S = list(SIDES)
    for a in (0, 2):
        page(f'<h2>الواجهات</h2><div class="g" style="grid-template-rows:1fr 1fr;height:216mm;gap:6mm">{svg(f"2{a}-elev-{S[a]}")}{svg(f"2{a+1}-elev-{S[a+1]}")}</div>')
    page(f'<h2>المقاطع</h2><div class="g" style="grid-template-rows:1fr 1fr;height:216mm;gap:6mm">{svg("30-section-a")}{svg("31-section-b")}</div>')
    for i, f in enumerate(F):
        if columns(m, f["id"]):
            extra = ""
            if i == 0:
                extra = "".join(f"<h3>بروز {c['length']:.2f} م</h3><p>{E(B.get("cantilever") or c['solution'])}</p>" for c in m["structure"].get("cantilevers", []))
            page(f'<div class="g t">{txt("structure", "النظام الإنشائي") if i == 0 else txt("structure_upper", "النظام الإنشائي")}<h3>{E(f["name"])}</h3>{extra}</div>{svg(f"4{i}-structure-{f["id"]}")}</div>')

    # ---- landscape and materials
    cnt = {}
    for t in m["landscape"].get("trees", []):
        cnt[t["species"]] = cnt.get(t["species"], 0) + 1
    rows = "".join(f'<tr><td>{E(s["name"])}</td><td dir="ltr" style="text-align:right"><i>{E(s.get("latin", ""))}</i></td><td class="n">{cnt.get(s["id"], 0) or s.get("qty", "")}</td><td class="n">{s["height"]} م</td><td class="n">{s["canopy"]} م</td><td>{E(s.get("why", ""))}</td></tr>' for s in m["landscape"].get("species", []))
    gimg = next((r["file"] for r in good if r.get("role") == "landscape"), None)
    page(f'<div class="g t">{txt("landscape", "الحديقة والمسبح")}</div><div style="display:flex;flex-direction:column;min-height:0"><table><tr><th>النبات</th><th>الاسم العلمي</th><th>العدد</th><th>الارتفاع</th><th>التاج</th><th>سبب الاختيار</th></tr>{rows}</table>' +
         (f'<div class="d" style="flex:1;min-height:0;margin-top:8mm">{img(gimg)}</div>' if gimg else "") + "</div></div>")
    ms = list({v["name"]: v for v in reversed([v for v in m["facade"].get("materials", {}).values() if v.get("name")])}.values())[::-1][:8]
    if ms:
        page(f'{txt("facade", "الخامات والواجهات")}</div><div class="sw" style="margin-top:8mm">' + "".join(f'<div><i style="background:{v["color"]}"></i><b>{E(v["name"])}</b></div>' for v in ms) + "</div>")
    for r in good:
        page(f'{img(r["file"])}<div class="cap">{E(r.get("caption", r.get("name", "")))}</div>', "full contain" if r.get("fit") == "contain" else "full")

    # ---- notes
    cf = d / "reports" / "check.json"
    open_ = []
    if cf.exists():
        ck = json.loads(cf.read_text("utf-8"))
        if ck["model_hash"] == h:
            open_ = [f["message"] for f in ck["findings"] if f["code"] not in ("REG-ASSUMED", "STALE", "RENDER-REVIEW")]
    lis = "".join(f"<li>{E(x)}</li>" for x in B.get("notes", []) + open_[:22])
    page(f'<div class="g t"><div><h2>ملاحظات قبل التنفيذ</h2><p>هذه دراسة معمارية أولية. الأعمدة والكمرات مقترحة للتنسيق المعماري وليست حساباً إنشائياً، ويلزم اعتمادها واعتماد الاشتراطات من مكتب مرخص والجهة المختصة قبل الترخيص والتنفيذ.</p></div><div><h3 style="margin-top:0">نقاط مفتوحة</h3><ul style="columns:2;column-gap:12mm;font-size:11pt">{lis or "<li>لا توجد</li>"}</ul></div></div>')

    html = d / "book.html"
    doc = "".join(pages)
    jd = d / ".book-img"
    jd.mkdir(exist_ok=True)
    for u in set(re.findall(r"renders/[\w./-]+\.png", doc)):  # PNG renders make a 100 MB PDF
        if (d / u).exists():
            j = jd / (u.replace("/", "-")[:-4] + ".jpg")
            Image.open(d / u).convert("RGB").save(j, quality=92, subsampling=0)
            doc = doc.replace(u, f".book-img/{j.name}")
    html.write_text(f'<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><title>{E(name)}</title><style>{font_css()}{CSS}</style><body>{doc}</body></html>', "utf-8")
    pdf = d / "booklet.pdf"
    r = subprocess.run(["node", str(HERE / "pdf.js"), str(html.resolve()), str(pdf.resolve())], capture_output=True, text=True)
    if r.returncode:
        sys.exit(r.stderr or r.stdout)
    return f"{pdf} — {len(pages)} صفحة"
