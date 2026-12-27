"""Reconcile report aggregates from a clean checkout, without any stock-level inputs."""

import csv
from math import isclose, prod
from pathlib import Path
from statistics import mean

REPORT = Path(__file__).resolve().parents[1] / "output/report"


def read(file):
    with (REPORT / file).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def close(a, b):
    if not isclose(float(a), float(b), abs_tol=1e-10, rel_tol=1e-10):
        raise ValueError(f"Unexpected difference: {a} vs {b}")


def monthly(rows):
    expected = [str(y * 100 + m) for y in range(2020, 2023) for m in range(1, 13)]
    ordered = sorted(rows, key=lambda row: row["ym"])
    if [row["ym"] for row in ordered] != expected:
        raise ValueError("Require one record per development month")
    return ordered


def verify():
    sample = monthly(read("../sample.csv"))
    funnel = read("funnel.csv")
    for year in ("2020", "2021", "2022"):
        (yr,) = [r for r in funnel if r["year"] == year]
        for orig, field in [
            ("common", "pool"),
            ("paired", "observed"),
            ("missing", "missing"),
        ]:
            close(
                yr[orig], sum(int(r[field]) for r in sample if r["ym"].startswith(year))
            )
    (total,) = [r for r in funnel if r["year"] == "all"]
    for col in ("course", "roe", "mom", "common", "paired", "missing"):
        close(total[col], sum(int(r[col]) for r in funnel if r["year"] != "all"))
    close(total["common"], int(total["paired"]) + int(total["missing"]))
    primary = monthly(read("study/primary.csv"))
    paired = {r["pair"]: r for r in read("study/paired.csv")}
    for name in ("P1", "P2", "P3", "P4"):
        d = [float(r[name]) for r in primary]
        close(mean(d), paired[name]["mean"])
        close(sum(x > 0 for x in d), paired[name]["wins"])
        close((sum(d) - max(d)) / 35, paired[name]["without_best"])
    raw = read("study/raw.csv")
    paths = {}
    summary = read("models/summary.csv")
    if len(summary) != 7 or {r["model"] for r in summary} != {
        "EP",
        "EQ3",
        "RIDGE3",
        "RF3",
        "GB",
        "MATCHED",
        "LAMBDA",
    }:
        raise ValueError("Expected seven scoring methods")
    for row in summary:
        key = row["model"]
        path = monthly(
            r for r in raw if r["policy"] == "standard" and r["score"] == key
        )
        paths[key] = path
        for metric in ("ic", "turnover"):
            close(mean(float(r[metric]) for r in path), row[metric])
        for metric in ("gross", "net"):
            close(
                prod(1 + float(r[metric]) for r in path) ** (1 / 3) - 1,
                row[metric + "_cagr"],
            )
    buffer = monthly(r for r in raw if r["policy"] == "buffer" and r["score"] == "RF3")
    for d, rf, ridge, b in zip(
        primary, paths["RF3"], paths["RIDGE3"], buffer, strict=True
    ):
        close(d["P2"], float(rf["ic"]) - float(ridge["ic"]))
        close(d["P3"], float(rf["net"]) - float(ridge["net"]))
        close(d["P4"], float(b["net"]) - float(rf["net"]))
    reviews = read("study/review.csv")
    if sorted(row["excluded"] for row in reviews) != ["2020", "2021", "2022", "none"]:
        raise ValueError("Missing leave-one-year-out checks")
    for row in reviews:
        subset = [r for r in primary if not r["ym"].startswith(row["excluded"])]
        close(len(subset), row["months"])
        for name in ("P1", "P2", "P3", "P4"):
            close(mean(float(r[name]) for r in subset), row[name])
        close(float(row["add_roe"]) + float(row["add_mom"]), row["P1"])
        close(float(row["gross_change"]) + float(row["drag_saved"]), row["P4"])
        for ic, net, field in [
            (True, True, "both"),
            (True, False, "ic_only"),
            (False, True, "net_only"),
            (False, False, "neither"),
        ]:
            close(
                sum(
                    (float(r["P2"]) > 0) == ic and (float(r["P3"]) > 0) == net
                    for r in subset
                ),
                row[field],
            )
    print("Verified sample counts, paired summaries, seven portfolios and RF buffer.")


if __name__ == "__main__":
    verify()
