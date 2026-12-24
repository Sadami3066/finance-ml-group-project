"""Small public HTTP data-source checks. No accounts, private tokens or trades.

The output is a diagnostic convenience sample, not a complete research dataset.
"""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "samples" / "http"


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    jobs = []
    for code in ["600519.SH", "000001.SZ", "300104.SZ"]:
        jobs.append(
            (
                "em_financial_" + code,
                "GET",
                "https://datacenter.eastmoney.com/api/data/v1/get",
                {
                    "reportName": "RPT_F10_FINANCE_MAINFINADATA",
                    "columns": "ALL",
                    "filter": '(SECUCODE="' + code + '")',
                    "pageSize": "200",
                    "pageNumber": "1",
                    "sortColumns": "REPORT_DATE",
                    "sortTypes": "-1",
                    "source": "HSF10",
                    "client": "PC",
                },
            )
        )
    jobs.append(
        (
            "em_history_600519",
            "GET",
            "https://push2his.eastmoney.com/api/qt/stock/kline/get",
            {
                "secid": "1.600519",
                "klt": "101",
                "fqt": "0",
                "beg": "20140101",
                "end": "20251231",
                "lmt": "4000",
                "fields1": "f1,f2,f3,f4,f5,f6",
                "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61",
            },
        )
    )
    jobs.append(
        (
            "cninfo_600519_2019_annual",
            "POST",
            "https://www.cninfo.com.cn/new/hisAnnouncement/query",
            {
                "pageNum": "1",
                "pageSize": "30",
                "tabName": "fulltext",
                "column": "sse",
                "plate": "",
                "stock": "600519,gssh0600519",
                "searchkey": "",
                "secid": "",
                "category": "category_ndbg_szsh;",
                "trade": "",
                "seDate": "2020-04-01~2020-05-01",
                "sortName": "time",
                "sortType": "asc",
                "isHLtitle": "true",
            },
        )
    )

    def fetch(job):
        name, method, url, params = job
        entry = {
            "name": name,
            "method": method,
            "url": url,
            "params": params,
            "retrieved_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        }
        try:
            headers = {"User-Agent": "Mozilla/5.0"}
            if method == "POST":
                headers["Referer"] = "https://www.cninfo.com.cn/"
                response = requests.post(url, data=params, headers=headers, timeout=25)
            else:
                response = requests.get(url, params=params, headers=headers, timeout=25)
            entry["http_status"] = response.status_code
            response.raise_for_status()
            body = response.json()
            payload = body.get("result") or body.get("data") or {}
            rows = payload.get("data", payload.get("klines", []))
            if "announcements" in body:
                rows = body.get("announcements") or []
            entry["row_count"] = len(rows)
            if rows and isinstance(rows[0], dict):
                entry["fields"] = list(rows[0])
            path = OUT / (name + ".json")
            path.write_bytes(response.content)
            entry.update(
                file=path.name,
                byte_size=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            )
            if "totalAnnouncement" in body:
                entry["provider_total"] = body["totalAnnouncement"]
            elif "count" in payload:
                entry["provider_total"] = payload["count"]
            if isinstance(payload, dict) and "pages" in payload:
                entry["provider_pages"] = payload["pages"]
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as exc:
            entry.update(exception=type(exc).__name__, message=str(exc)[:300])
        print(
            name,
            entry.get("http_status", entry.get("exception")),
            entry.get("row_count", "?"),
            flush=True,
        )
        return entry

    with ThreadPoolExecutor(max_workers=3) as executor:
        entries = list(executor.map(fetch, jobs))
    (OUT / "manifest.json").write_text(
        json.dumps(
            {
                "purpose": "Public source availability audit, no strategy results",
                "queries": entries,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
