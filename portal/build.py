"""Publish offline chapters from frozen 015 holdout aggregates and 016 diagnostics."""

import csv
import json
import math
from pathlib import Path

if __package__:
    from . import chapters
else:
    import chapters

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "output/report/forward/holdout"
DIAG = ROOT / "output/report/forward/diagnostics"
MONTHS = [f"{y}{m:02}" for y in (2023, 2024, 2025) for m in range(1, 13)]
MODES = ["raw", "within", "exclude_small", "neutral"]


def read(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_diag(name):
    with (DIAG / f"{name}.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def one(rows, **keys):
    (row,) = [r for r in rows if all(r[k] == v for k, v in keys.items())]
    return row


def data():
    series = read("styles")
    summary = read("style_summary")
    paths = {}
    for mode in MODES:
        paths[mode] = []
        for score in ("GB7", "EP"):
            selected = [r for r in series if r["mode"] == mode and r["score"] == score]
            if [r["ym"] for r in selected] != MONTHS:
                raise ValueError("Incomplete or reordered series")
            nav = [1.0]
            for row in selected:
                n = float(row["nav"])
                if n <= 0 or not math.isclose(n, nav[-1] * (1 + float(row["ret"]))):
                    raise ValueError("NAV reconciliation failed")
                nav.append(n)
            net = float(one(summary, mode=mode, score=score)["net"])
            if not math.isclose(nav[-1] ** (1 / 3) - 1, net):
                raise ValueError("Annualization changed")
            paths[mode].append({"nav": nav, "net": net})

    ws = [
        r
        for r in read_diag("weighting_summary")
        if r["period"] == "holdout" and r["bps"] == "10"
    ]
    ar = [
        r
        for r in read_diag("alpha_regression")
        if r["period"] == "holdout"
        and r["bps"] == "10"
        and r["factor_set"] == "VW"
        and r["spec"] == "three_factor"
    ]
    order = ["EP", "R3", "RF3", "R7", "RF7", "GB7"]
    weighting = {
        w: [
            [
                float(one(ws, weight=w, score=s)["cagr"]),
                float(one(ws, weight=w, score=s)["ir"]),
                float(one(ar, weight=w, score=s)["alpha_ann"]),
                float(one(ws, weight=w, score=s)["drawdown"]),
            ]
            for s in order
        ]
        for w in ("VW", "EW")
    }

    # Refuse to silently reuse the written interpretation after a data change.
    checks = [
        (paths["raw"][0]["net"], 0.2269),
        (paths["raw"][1]["net"], 0.1562),
        (paths["within"][0]["net"], 0.1561),
        (paths["within"][1]["net"], 0.1607),
        (weighting["VW"][2][0], 0.1778),
        (weighting["VW"][5][0], 0.0739),
        (weighting["VW"][4][0], 0.2091),
        (float(one(read("inference"), pair="P2")["holm"]), 0.0199),
        (float(one(read("inference"), pair="P1")["holm"]), 1),
    ]
    if any(round(x, 4) != expected for x, expected in checks):
        raise ValueError("Review narrative against new data")

    core = read("core_monthly")
    main = {}
    stats = read("core_summary")
    for mode, pairs in {
        "P1": [("R3", "standard"), ("R1", "standard")],
        "P2": [("RF3", "standard"), ("R3", "standard")],
        "P3": [("RF3", "standard"), ("R3", "standard")],
        "P4": [("RF3", "buffer"), ("RF3", "standard")],
    }.items():
        main[mode] = []
        for score, policy in pairs:
            rows = [r for r in core if r["score"] == score and r["mode"] == policy]
            if [r["ym"] for r in rows] != MONTHS:
                raise ValueError("Missing month")
            ic = mode in ("P1", "P2")
            values = [float(r["ic" if ic else "nav"]) for r in rows]
            net = sum(values) / 36 if ic else values[-1] ** (1 / 3) - 1
            expected = one(stats, mode=policy, score=score)
            if not math.isclose(net, float(expected["ic" if ic else "net"])):
                raise ValueError("Core summary mismatch")
            if not ic and any(
                not math.isclose(v, prior * (1 + float(r["ret"])))
                for prior, r, v in zip([1] + values[:-1], rows, values, strict=True)
            ):
                raise ValueError("Core NAV reconciliation failed")
            main[mode].append({"nav": values if ic else [1] + values, "net": net})
    return {"paths": main, "weighting": weighting}


def build(out):
    folder = Path(__file__).parent
    html = (folder / "template.html").read_text(encoding="utf-8")
    db = chapters.datasets()
    pages = {
        key + ".html": chapters.render(key, html, db)
        for key in chapters.PAGES
        if key != "index"
    }
    html = html.replace("{{NAV}}", chapters.nav("index"))
    for key, file in [
        ("CSS", "style.css"),
        ("GRAPH", "plot.js"),
        ("PLOT", "plot.html"),
        ("JS", "chart.js"),
    ]:
        html = html.replace("{{" + key + "}}", (folder / file).read_text(encoding="utf-8"))
    html = html.replace(
        "{{DATA}}", json.dumps(data(), allow_nan=False, separators=(",", ":"))
    )
    out.mkdir(exist_ok=True)
    if any(
        p.name not in {*pages, "index.html", "validation.html"} or p.is_symlink()
        for p in out.iterdir()
    ):
        raise ValueError("Unexpected file in publication directory")
    legacy = out / "validation.html"
    if legacy.exists():
        if (
            legacy.read_bytes()
            != (ROOT / "records/archive/validation.html").read_bytes()
        ):
            raise ValueError("Unrecognized legacy output")
        legacy.unlink()
    (out / "index.html").write_text(html, encoding="utf-8")
    for name, content in pages.items():
        (out / name).write_text(content, encoding="utf-8")
    print("Research chapters built", 1 + len(pages))


if __name__ == "__main__":
    build(ROOT / "_site")
