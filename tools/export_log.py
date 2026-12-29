"""Export a minimal operation index. Review the resulting JSON before committing."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name")
    parser.add_argument("ids", nargs="+")
    args = parser.parse_args()
    for value in [args.name, *args.ids]:
        if not value.replace("-", "").replace("_", "").isalnum():
            parser.error("Use only letters, numbers, dash and underscore")
    rows = []
    for step in args.ids:
        src = Path(".private/operations") / step / "record.json"
        row = json.loads(src.read_text(encoding="utf-8"))
        if row["id"] != step or row["status"] not in ("passed", "failed"):
            raise ValueError("Invalid step")
        public = {
            key: row[key]
            for key in (
                "id",
                "purpose",
                "started",
                "finished",
                "commit",
                "python",
                "status",
                "returncode",
                "runner_sha256",
                "log_sha256",
            )
            if key in row
        }
        public["dirty"] = bool(row["state"]) if row["state"] is not None else None
        public["input_hashes"] = sorted(x for x in row.get("inputs", {}).values() if x)
        public["output_hashes"] = sorted(
            x for x in row.get("outputs", {}).values() if x
        )
        rows.append(public)
    dest = Path("records/operations") / (args.name + ".json")
    with dest.open("x", encoding="utf-8") as f:
        f.write(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
