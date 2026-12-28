import re

import pytest

from portal import build as site


def test_only_single_aggregate_page(tmp_path):
    out = tmp_path / "_site"
    site.build(out)
    assert [p.name for p in out.iterdir()] == ["index.html"]
    html = (out / "index.html").read_text()
    for term in (
        "ts_code",
        ".private",
        "#tasks",
        "validation.html",
        "{{DATA}}",
        "tasks.json",
        "202212",
    ):
        assert term not in html
    for anchor in re.findall('href="#([^"]+)"', html):
        assert f'id="{anchor}"' in html
    for mode in site.MODES:
        assert f'data-id="{mode}"' in html
    (out / "extra.csv").touch()
    with pytest.raises(ValueError, match="Unexpected"):
        site.build(out)


def test_invalid_monthly_nav_blocks_publication(monkeypatch):
    read = site.read

    def corrupted(name):
        rows = read(name)
        if name == "styles":
            rows[0]["nav"] = "1.89"
        return rows

    monkeypatch.setattr(site, "read", corrupted)
    with pytest.raises(ValueError, match="NAV"):
        site.data()
