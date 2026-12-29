from pathlib import Path

import pytest
import yaml

from tools.check import check_links, check_readme

ROOT = Path(__file__).resolve().parents[1]


def test_summary_matches_tables_and_rejects_drift():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    check_readme(text)
    with pytest.raises(ValueError, match="README"):
        check_readme(text.replace("| 单 EP |", "| 错误对照 |"))


def test_local_links():
    check_links()


def test_development_boundary():
    spec = yaml.safe_load((ROOT / "configs/research_spec.yaml").read_text(encoding="utf-8"))
    dev = yaml.safe_load((ROOT / "configs/development.yaml").read_text(encoding="utf-8"))
    assert spec["project"]["run_enabled"] is False
    assert dev["outer_years"] == [2020, 2021, 2022]
    assert max(dev["outer_years"]) < min(spec["sample"]["test_signal_years"])


def test_archive_does_not_inherit_parent_git_metadata(tmp_path, monkeypatch):
    from tools import record

    monkeypatch.setattr(record, "ROOT", tmp_path)
    assert record.git("rev-parse", "HEAD") is None
