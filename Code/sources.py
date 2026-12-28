"""Local, private inputs. Run from repository root. Never download teacher outputs."""

import argparse
import hashlib
import json
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

RAW = Path("data/raw")
PANEL = RAW / "ep_ml_panel.parquet"
PANEL_SHA = "5c1ceab6f7322db11c97fd0a11e16f40054876df74333a9d7ea05a6e96ed18f9"
URL = "https://datacenter.eastmoney.com/api/data/v1/get"
YEARS = range(2013, 2022)  # last annual report available at a 2022 signal
FIELDS = (
    "SECUCODE,SECURITY_CODE,NOTICE_DATE,UPDATE_DATE,REPORTDATE,WEIGHTAVG_ROE,ORG_CODE"
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data, source):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() != data:
        raise ValueError(f"Input changed: {path}. Keep each version separately.")
    if not path.exists():
        with path.open("xb") as f:
            f.write(data)
        meta = {
            "sha256": digest(data),
            "size": len(data),
            "source": source,
            "saved_utc": datetime.now(UTC).isoformat(),
        }
        path.with_suffix(".meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def read_checked(path):
    body = path.read_bytes()
    meta = json.loads(path.with_suffix(".meta.json").read_text(encoding="utf-8"))
    if digest(body) != meta["sha256"]:
        raise ValueError(f"Checksum mismatch: {path}")
    return body


def course(path):
    if path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as z:
            (member,) = [
                n for n in z.namelist() if n.endswith("/data/ep_ml_panel.parquet")
            ]
            body = z.read(member)
    else:
        body = path.read_bytes()
    if digest(body) != PANEL_SHA:
        raise ValueError("Unexpected teacher file version. Verify mapping before use.")
    save(PANEL, body, path.name)


def get_page(year, page):
    path = RAW / f"roe/{year}-{page:02}.json"
    if path.exists():
        return json.loads(read_checked(path))["result"]
    params = {
        "reportName": "RPT_LICO_FN_CPD",
        "columns": FIELDS,
        "filter": f"""(REPORTDATE='{year}-12-31')(SECURITY_TYPE_CODE in ("058001001","058001008"))""",
        "pageSize": 500,
        "pageNumber": page,
        "sortColumns": "SECUCODE",
        "sortTypes": 1,
        "source": "WEB",
        "client": "PC",
    }
    url = URL + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        time.sleep(0.35 + 2 * attempt)
        try:
            with urllib.request.urlopen(url, timeout=25) as res:
                body = res.read()
            obj = json.loads(body)
            if not obj.get("success") or not obj.get("result"):
                raise ValueError(obj.get("message"))
            break
        except (OSError, ValueError):
            if attempt == 3:
                raise
    save(path, body, url)
    return obj["result"]


def annual(year, online=False):
    records = []
    page = 1
    while True:
        obj = (
            get_page(year, page)
            if online
            else json.loads(read_checked(RAW / f"roe/{year}-{page:02}.json"))["result"]
        )
        if page == 1:
            count, pages = obj["count"], obj["pages"]
        if (count, pages) != (obj["count"], obj["pages"]):
            raise ValueError("Pagination changed")
        records.extend(obj["data"])
        if page == pages:
            break
        page += 1
    if len(records) != count or len({r["SECUCODE"] for r in records}) != count:
        raise ValueError(f"Duplicate/incomplete annual records {year}")
    if any(r["REPORTDATE"][:10] != f"{year}-12-31" for r in records):
        raise ValueError(f"Wrong fiscal year {year}")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", type=Path)
    parser.add_argument("--annual", action="store_true")
    args = parser.parse_args()
    if args.panel:
        course(args.panel)
    if args.annual:
        for year in YEARS:
            print(year, len(annual(year, online=True)), flush=True)
