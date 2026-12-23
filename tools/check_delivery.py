"""Validate the two review tracks without opening any private research data."""

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
TRACKS = ["presentation", "report"]
MANIFEST = ROOT / "records/v1_snapshot.json"


def validate():
    versions = []
    for name in TRACKS:
        folder = OUT / name
        if not (folder / "final").is_dir():
            raise ValueError(f"Missing {name}/final")
        dirs = {
            p.name
            for p in folder.iterdir()
            if p.is_dir() and re.fullmatch(r"v[1-9]\d*", p.name)
        }
        versions.append(dirs)
        for version in dirs:
            review = folder / version / "README.md"
            if not review.exists() or len(review.read_text().strip()) < 80:
                raise ValueError(f"Empty review: {review}")
            for p in review.parent.rglob("*"):
                if p.suffix.lower() in {
                    ".pdf",
                    ".doc",
                    ".docx",
                    ".ppt",
                    ".pptx",
                    ".odp",
                    ".odt",
                }:
                    raise ValueError(f"Use final for manuscripts and slides: {p}")
    if versions[0] != versions[1] or not {"v1", "v2"}.issubset(versions[0]):
        raise ValueError(f"Missing paired output: {versions}")
    manifest = json.loads(MANIFEST.read_text())
    for f, h in manifest["files"].items():
        if hashlib.sha256((ROOT / f).read_bytes()).hexdigest() != h:
            raise ValueError(f"Frozen V1 file changed: {f}")
    docs = list(OUT.glob("*/*/README.md")) + [
        ROOT / "README.md",
        ROOT / "RESEARCH_PLAN.md",
        OUT / "README.md",
        ROOT / "docs/REQUIREMENTS.md",
        ROOT / "records/SOURCES.md",
    ]
    for doc in docs:
        for target in re.findall(r"\]\(([^)]+)\)", doc.read_text()):
            if target.startswith(("https://", "http://", "#")):
                continue
            if not (doc.parent / target.split("#")[0]).exists():
                raise ValueError(f"{doc.name} missing {target}")
    print(
        "Paired versions:",
        sorted(versions[0]),
        "V1 checksums:",
        len(manifest["files"]),
        "Local links OK.",
    )


if __name__ == "__main__":
    validate()
