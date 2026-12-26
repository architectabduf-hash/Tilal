#!/usr/bin/env python3
"""Villa office command line.

  villa.py new <slug>                       create a project folder
  villa.py check <project> [--stage concept|design|final]
  villa.py climate <project>                sun and wind measured per room -> reports/climate.md
  villa.py draw <project>                   all SVG drawings, areas, shadows
  villa.py show <project> [sheet ...]       PNG previews to look at -> drawings/png
  villa.py render <project> [camera ...] [--draft]
  villa.py hash <project>                   fingerprint of the current model
  villa.py book <project>                   PDF booklet
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vlib  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["new", "check", "climate", "draw", "show", "render", "hash", "book"])
    ap.add_argument("project")
    ap.add_argument("items", nargs="*")
    ap.add_argument("--stage", default="design", choices=["concept", "design", "final"])
    ap.add_argument("--draft", action="store_true")
    a = ap.parse_args()
    if a.cmd == "new":
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.project):
            sys.exit("اسم المجلد بحروف لاتينية صغيرة وأرقام وشرطات فقط")
        d = HERE.parent / "projects" / a.project
        if d.exists():
            sys.exit(f"المشروع موجود مسبقاً: {d}")
        for s in ("model", "reports", "concepts", "renders", "input"):
            (d / s).mkdir(parents=True)
        print(d)
        return
    d = Path(a.project)
    if not d.is_dir():
        d = HERE.parent / "projects" / a.project
    if not d.is_dir():
        sys.exit(f"لا يوجد مشروع: {a.project}")
    m = vlib.load(d)
    if a.cmd == "hash":
        print(vlib.model_hash(m))
    elif a.cmd == "check":
        import check
        F = check.run(m, a.stage)
        (d / "reports").mkdir(exist_ok=True)
        ne = sum(f["severity"] == "ERROR" for f in F)
        (d / "reports" / "check.json").write_text(json.dumps(
            dict(model_hash=vlib.model_hash(m), stage=a.stage, errors=ne, warnings=len(F) - ne, findings=F), ensure_ascii=False, indent=1), "utf-8")
        for f in F:
            print(f"{f['severity']:5} [{f['owner']}] {f['code']}: {f['message']}")
        print(f"\nأخطاء: {ne} — تنبيهات: {len(F)-ne}")
        sys.exit(1 if ne else 0)
    elif a.cmd == "climate":
        import climate
        t = climate.table(m)
        (d / "reports").mkdir(exist_ok=True)
        (d / "reports" / "climate.md").write_text("# الشمس والرياح لكل فراغ\n\n" + t + "\n", "utf-8")
        print(t)
    elif a.cmd == "draw":
        import draw
        print("\n".join(draw.draw_all(m)))
    elif a.cmd == "show":
        o = d / "drawings" / "png"
        o.mkdir(parents=True, exist_ok=True)
        for f in sorted((d / "drawings").glob("*.svg")):
            if not a.items or any(i in f.stem for i in a.items):
                subprocess.run(["node", str(HERE / "shot.js"), str(f), str(o / f"{f.stem}.png"), "1500"], check=True)
                print(o / f"{f.stem}.png")
    elif a.cmd == "render":
        import render3d
        for r in render3d.shoot(m, a.items, (900, 600) if a.draft else (1500, 1000), 24 if a.draft else 48):
            print(r["path"], r["mood"], r["sun_altitude"])
    elif a.cmd == "book":
        import book
        print(book.build(m))


if __name__ == "__main__":
    main()
