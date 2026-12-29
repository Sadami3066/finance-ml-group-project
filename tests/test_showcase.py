import re

import pytest

from portal import build as site
from portal import chapters


def test_public_chapters_and_navigation(tmp_path):
    out = tmp_path / "_site"
    site.build(out)
    pages = {p.name: p.read_text(encoding="utf-8") for p in out.iterdir()}
    assert set(pages) == {
        f"{k}.html"
        for k in [
            "index",
            "design",
            "sample",
            "models",
            "style",
            "trading",
            "tables",
            "code",
        ]
    }
    db = chapters.datasets()
    tables = {period + "/" + name for period, group in db.items() for name in group}
    functions = {fn["name"] for fn in chapters.sources()}
    assert len(tables) == 45 and len(functions) == 13
    for name, html in pages.items():
        assert "{{" not in html
        assert 'href="' + name + '" aria-current="page"' in html
        assert all(f'href="{page}"' in html for page in pages)
        for href in re.findall(r'<a [^>]*href="([^"]+)"', html):
            if href.startswith("https://"):
                continue
            path, _, anchor = href.partition("#")
            path = path or name
            assert path in pages
            if not anchor or f'id="{anchor}"' in pages[path]:
                continue
            assert (path == "code.html" and anchor in functions) or (
                path == "tables.html" and anchor in tables
            ), href

    home = pages["index.html"]
    for term in (
        "ts_code",
        ".private",
        "#tasks",
        "validation.html",
        "tasks.json",
        "202212",
    ):
        assert term not in home
    for mode in ("P1", "P2", "P3", "P4"):
        assert f'data-id="{mode}"' in home
        assert home.index(f"<small>{mode}") < home.index('id="style"')
    assert 'data-id="VW"' in home and 'data-id="EW"' in home
    assert "十一因子" not in pages["models.html"]
    for k in ("B0", "B1", "F1", "F2", "M1", "M2", "T1", "T2"):
        assert k in pages["design.html"]
    (out / "extra.csv").touch()
    with pytest.raises(ValueError, match="Unexpected"):
        site.build(out)


def test_public_table_schema_is_fixed(tmp_path, monkeypatch):
    monkeypatch.setattr(chapters, "FORWARD", tmp_path)
    (tmp_path / "holdout").mkdir()
    (tmp_path / "holdout" / "sample.csv").write_text("ym,ts_code\n202301,example\n", encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        chapters.datasets()


def test_code_must_match_freeze(tmp_path, monkeypatch):
    path = tmp_path / chapters.FUNCTIONS[0][0]
    path.parent.mkdir()
    path.write_text("# modified", encoding="utf-8")
    monkeypatch.setattr(chapters, "ROOT", tmp_path)
    with pytest.raises(ValueError, match="frozen"):
        chapters.sources()


@pytest.mark.parametrize(
    ("file", "score"), [("styles", "GB7"), ("core_monthly", "RF3")]
)
def test_invalid_monthly_nav_blocks_publication(monkeypatch, file, score):
    read = site.read

    def corrupted(name):
        rows = read(name)
        if name == file:
            next(r for r in rows if r["score"] == score)["nav"] = "1.89"
        return rows

    monkeypatch.setattr(site, "read", corrupted)
    with pytest.raises(ValueError, match="NAV"):
        site.data()
