"""Verify saved sample hashes and produce coverage diagnostics, never model scores."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
BS = ROOT / "samples" / "baostock"
HTTP = ROOT / "samples" / "http"


def read_csv(path):
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def main():
    bm = json.loads((BS / "manifest.json").read_text(encoding="utf-8"))
    hm = json.loads((HTTP / "manifest.json").read_text(encoding="utf-8"))
    if not bm.get("finished_at"):
        raise RuntimeError("BaoStock audit has not finished")
    checked = 0
    for folder, manifest in [(BS, bm), (HTTP, hm)]:
        for entry in manifest["queries"]:
            if entry.get("file"):
                actual = hashlib.sha256(
                    (folder / entry["file"]).read_bytes()
                ).hexdigest()
                if actual != entry["sha256"]:
                    raise RuntimeError("Hash mismatch: " + entry["file"])
                checked += 1

    basic = read_csv(BS / "stock_basic_all.csv")
    basic_stock = basic[basic["type"].eq("1")]
    # Explicitly omit B shares/indices/ETFs; this is a diagnostic classification.
    a_mask = basic_stock["code"].str.match(
        r"^(sh\.(600|601|603|605|688|689)|sz\.(000|001|002|003|300|301))\d{3}$"
    )
    basic_a = basic_stock[a_mask]
    coverage = []
    for entry in bm["queries"]:
        if not entry["name"].startswith("daily_"):
            continue
        code = entry["params"]["code"]
        annual = [
            x for x in bm["queries"] if x["name"].startswith("annual_" + code + "_")
        ]
        annual_rows = sum(x.get("row_count", 0) for x in annual)
        rows = read_csv(BS / entry["file"])
        zero = rows[rows["tradestatus"].eq("0")]
        coverage.append(
            {
                "code": code,
                "start": entry.get("date_range", [None, None])[0],
                "end": entry.get("date_range", [None, None])[1],
                "daily_rows": entry["row_count"],
                "pe_nonempty": entry["pe_nonempty"],
                "pe_positive": entry["pe_positive"],
                "pe_nonpositive": entry["pe_nonpositive"],
                "suspended_or_nontrading_rows": len(zero),
                "ST_rows": int(rows["isST"].eq("1").sum()),
                "annual_queries": len(annual),
                "annual_nonempty_rows": annual_rows,
                "nontrading_rows_with_carried_positive_close": int(
                    pd.to_numeric(zero["close"], errors="coerce").gt(0).sum()
                ),
            }
        )
    pd.DataFrame(coverage).to_csv(ROOT / "sample_coverage.csv", index=False)

    baoprice = read_csv(BS / "daily_sh.600519.csv")
    em = json.loads((HTTP / "em_history_600519.json").read_text(encoding="utf-8"))["data"]["klines"]
    emprice = pd.DataFrame(
        [row.split(",") for row in em],
        columns=[
            "date",
            "open",
            "close",
            "high",
            "low",
            "volume",
            "amount",
            "amplitude",
            "pctChange",
            "change",
            "turnover",
        ],
    )
    compared = baoprice.merge(emprice, on="date", suffixes=("_bao", "_em"))
    diffs = {}
    for field in ["open", "close", "high", "low"]:
        delta = (
            pd.to_numeric(compared[field + "_bao"])
            - pd.to_numeric(compared[field + "_em"])
        ).abs()
        diffs[field] = {
            "max_absolute_difference_cny": float(delta.max()),
            "rows_different_by_more_than_0_01": int(delta.gt(0.010001).sum()),
        }

    em_financial = []
    for entry in hm["queries"]:
        if not entry["name"].startswith("em_financial_") or not entry.get("file"):
            continue
        body = json.loads((HTTP / entry["file"]).read_text(encoding="utf-8"))
        rows = (body.get("result") or {}).get("data") or []
        em_financial.append(
            {
                "source": entry["name"],
                "rows": len(rows),
                "report_date_min": min((x["REPORT_DATE"] for x in rows), default=None),
                "report_date_max": max((x["REPORT_DATE"] for x in rows), default=None),
                "update_after_notice_rows": sum(
                    bool(
                        x.get("NOTICE_DATE")
                        and x.get("UPDATE_DATE")
                        and x["UPDATE_DATE"] > x["NOTICE_DATE"]
                    )
                    for x in rows
                ),
                "warning": "UPDATE_DATE after NOTICE_DATE does not alone prove a value changed; original vintages are unverified.",
            }
        )

    universe = []
    for entry in bm["queries"]:
        if not entry["name"].startswith("universe_"):
            continue
        rows = read_csv(BS / entry["file"])
        universe.append(
            {
                "date": entry["params"]["day"],
                "all_security_rows": len(rows),
                "diagnostic_A_stock_matches": int(
                    rows["code"].isin(basic_a["code"]).sum()
                ),
                "contains_later_delisted_le_shi": bool(
                    rows["code"].eq("sz.300104").any()
                ),
                "contains_later_merged_wuhan_steel": bool(
                    rows["code"].eq("sh.600005").any()
                ),
            }
        )
    # Availability only: no fitting, score comparison, IC or portfolio calculation.
    calendar = read_csv(BS / "calendar.csv")
    trading = pd.to_datetime(
        calendar.loc[calendar["is_trading_day"].eq("1"), "calendar_date"]
    )
    month_ends = trading.groupby(trading.dt.to_period("M")).max()
    smoke_parts = []
    for code in ["sh.600519", "sz.000651"]:
        raw = read_csv(BS / ("daily_" + code + ".csv")).set_index("date")
        adjusted = read_csv(BS / ("adjusted_" + code + ".csv")).set_index("date")
        dates = month_ends.dt.strftime("%Y-%m-%d")
        monthly = pd.DataFrame(
            {"ym": month_ends.index.astype(str), "signal_date": dates.to_numpy()}
        )
        monthly["adjusted_close"] = pd.to_numeric(
            adjusted["close"].reindex(dates).to_numpy(), errors="coerce"
        )
        pe = pd.to_numeric(raw["peTTM"].reindex(dates).to_numpy(), errors="coerce")
        monthly["ep"] = 1 / pd.Series(pe).where(pd.Series(pe).gt(0))
        monthly["mom_12_2"] = (
            monthly["adjusted_close"].shift(1) / monthly["adjusted_close"].shift(12) - 1
        )
        financial = pd.concat(
            [read_csv(path) for path in BS.glob("annual_" + code + "_*.csv")],
            ignore_index=True,
        )
        values, releases, ages = [], [], []
        for signal in monthly["signal_date"]:
            available = financial[financial["pubDate"].lt(signal)].sort_values(
                ["statDate", "pubDate"]
            )
            if len(available):
                row = available.iloc[-1]
                age = (pd.Timestamp(signal) - pd.Timestamp(row["pubDate"])).days
                value = (
                    pd.to_numeric(row["roeAvg"], errors="coerce")
                    if age <= 550
                    else float("nan")
                )
                values.append(value)
                releases.append(row["pubDate"])
                ages.append(age)
            else:
                values.append(float("nan"))
                releases.append("")
                ages.append(None)
        monthly["roe_latest_revision"] = values
        monthly["roe_publication_date"] = releases
        monthly["roe_age_days"] = ages
        monthly["code"] = code
        monthly["vintage_quality"] = "latest_revised_original_vintage_unverified"
        smoke_parts.append(monthly[monthly["ym"].between("2015-01", "2025-12")])
    smoke = pd.concat(smoke_parts, ignore_index=True)
    smoke.to_csv(BS / "derived_feature_join_smoke.csv", index=False)
    summary = {
        "purpose": "Data availability evidence only, not baseline empirical results",
        "audit_finished_at": bm["finished_at"],
        "verified_file_hashes": checked,
        "baostock_query_count": len(bm["queries"]),
        "baostock_reported_error_queries": [
            x["name"] for x in bm["queries"] if x.get("error_code") != "0"
        ],
        "http_query_count": len(hm["queries"]),
        "total_daily_rows": sum(x["daily_rows"] for x in coverage),
        "total_annual_nonempty_rows": sum(x["annual_nonempty_rows"] for x in coverage),
        "master_all_instrument_rows": len(basic),
        "master_stock_rows": len(basic_stock),
        "master_stock_current_status_counts": basic_stock["status"]
        .value_counts()
        .to_dict(),
        "master_diagnostic_A_rows": len(basic_a),
        "historical_universe_checks": universe,
        "independent_price_comparison": {
            "stock": "sh.600519",
            "matched_days": len(compared),
            "differences": diffs,
        },
        "eastmoney_financial_coverage": em_financial,
        "feature_join_smoke": {
            "securities": ["sh.600519", "sz.000651"],
            "candidate_stock_months": len(smoke),
            "complete_EP_ROE_MOM_rows": int(
                smoke[["ep", "roe_latest_revision", "mom_12_2"]]
                .notna()
                .all(axis=1)
                .sum()
            ),
            "warning": "Two-stock convenience sample; original financial vintages and full research data contract remain unverified; no predictive or portfolio result.",
        },
        "not_verified": [
            "full market annual financial coverage",
            "original financial vintages",
            "historical daily total market capitalization from free providers",
            "industry migration correctness",
            "directional execution at limits",
            "complete delisting/merger settlement",
            "a statistical research baseline",
        ],
    }
    (ROOT / "audit_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
