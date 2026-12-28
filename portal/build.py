"""Publish one offline HTML file from explicitly selected holdout aggregates."""

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "output/report/forward/holdout"
MONTHS = [f"{y}{m:02}" for y in (2023, 2024, 2025) for m in range(1, 13)]
MODES = ["raw", "within", "exclude_small", "neutral"]


def read(name):
    with (DATA / f"{name}.csv").open(encoding="utf-8") as f:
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
    extra = read("extra_summary")
    factors = {
        m: [
            [float(one(extra, score=m + k)[col]) for col in ("ic", "net", "drawdown")]
            for k in ("7", "9F", "9L", "11")
        ]
        for m in ("GB", "R")
    }
    # Refuse to silently reuse the written interpretation after a data change.
    checks = [
        (paths["raw"][0]["net"], 0.2269),
        (paths["raw"][1]["net"], 0.1562),
        (paths["within"][0]["net"], 0.1561),
        (paths["within"][1]["net"], 0.1607),
        (factors["GB"][3][1], 0.2495),
        (factors["R"][3][1], 0.1980),
        (float(one(read("inference"), pair="P2")["holm"]), 0.0199),
        (float(one(read("inference"), pair="P1")["holm"]), 1),
    ]
    if any(round(x, 4) != expected for x, expected in checks):
        raise ValueError("Review narrative against new data")
    return {"paths": paths, "factors": factors}


def build(out):
    folder = Path(__file__).parent
    html = (folder / "template.html").read_text()
    for key, file in [("CSS", "style.css"), ("JS", "chart.js")]:
        html = html.replace("{{" + key + "}}", (folder / file).read_text())
    html = html.replace(
        "{{DATA}}", json.dumps(data(), allow_nan=False, separators=(",", ":"))
    )
    out.mkdir(exist_ok=True)
    if any(
        p.name not in {"index.html", "validation.html"} or p.is_symlink()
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
    print("Research page built", len(html.encode()), "bytes")


if __name__ == "__main__":
    build(ROOT / "_site")
