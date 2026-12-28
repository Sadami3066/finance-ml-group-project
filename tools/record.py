"""Run one research step from repository root and journal success or failure."""

import argparse
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def snapshot(paths):
    result = {}
    for item in paths:
        p = Path(item)
        if p.is_absolute() or not p.resolve().is_relative_to(ROOT):
            raise ValueError("Use paths relative to the repository")
        for f in sorted(p.rglob("*")) if p.is_dir() else [p]:
            if not f.resolve().is_relative_to(ROOT):
                raise ValueError("External file references are not allowed")
            if f.is_file() and "__pycache__" not in f.parts:
                result[str(f)] = sha(f)
            elif not f.exists():
                result[str(f)] = None
    return result


def now():
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")


def git(*args):
    # An exported submission may be unpacked inside another Git project.
    if not (ROOT / ".git").exists():
        return None
    return subprocess.check_output(["git", *args], text=True).strip()


def main():
    os.chdir(ROOT)
    a = argparse.ArgumentParser()
    a.add_argument("--id", required=True)
    a.add_argument("--purpose", required=True)
    a.add_argument("--input", action="append", default=[])
    a.add_argument("--output", action="append", default=[])
    a.add_argument("cmd", nargs=argparse.REMAINDER)
    args = a.parse_args()
    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if not cmd or not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]+", args.id):
        a.error("Use a unique step ID and a command after --")
    if re.search(
        r"(?i)(token|password|secret|api[_-]?key|/home/|wxid_|gh[pousr]_)",
        " ".join(cmd),
    ):
        a.error("Remove credentials and personal paths. Use relative paths.")
    folder = Path(".private/operations") / args.id
    folder.mkdir(parents=True, exist_ok=False)
    manifest = folder / "record.json"
    info = {
        "id": args.id,
        "purpose": args.purpose,
        "argv": cmd,
        "started": now(),
        "commit": git("rev-parse", "HEAD"),
        "branch": git("branch", "--show-current"),
        "state": git("status", "--porcelain", "-uall"),
        "python": platform.python_version(),
        "runner_sha256": sha(Path(__file__)),
        "status": "started",
    }

    def save():
        tmp = manifest.with_suffix(".tmp")
        tmp.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(manifest)

    save()
    rc = 1
    try:
        info["inputs"] = snapshot(args.input)
        info["before"] = snapshot(args.output)
        save()
        if None in info["inputs"].values():
            raise FileNotFoundError("One or more recorded inputs are missing")
        with (folder / "console.log").open("wb") as log:
            rc = subprocess.run(
                cmd, check=False, stdout=log, stderr=subprocess.STDOUT
            ).returncode
        info["command_returncode"] = rc
        info["outputs"] = snapshot(args.output)
        if not rc and None in info["outputs"].values():
            raise FileNotFoundError("Missing declared output")
    except (OSError, ValueError, KeyboardInterrupt) as exc:
        info["error"] = repr(exc)
        rc = 1
    finally:
        info.update(finished=now(), status="failed" if rc else "passed", returncode=rc)
        if (folder / "console.log").exists():
            info["log_sha256"] = sha(folder / "console.log")
        save()
        print(manifest, info["status"], info.get("error", ""))
    if (folder / "console.log").exists():
        with (folder / "console.log").open("rb") as log:
            log.seek(max(0, (folder / "console.log").stat().st_size - 1800))
            print(log.read().decode(errors="replace"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
