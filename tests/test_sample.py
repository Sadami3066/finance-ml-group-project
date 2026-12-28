import pandas as pd
import pytest

from tools.audit_sample import (
    MODELS,
    REPORT,
    TABLES,
    book_rows,
    public_counts,
    rebuild_targets,
)


def test_public_sample_matches_all_books():
    m = pd.read_csv(TABLES / "monthly_ic.csv")
    t = book_rows(pd.read_csv(TABLES / "trades_base.csv"))
    result = public_counts(m, t)
    assert result.to_csv(lineterminator="\n") == REPORT.read_text(encoding="utf-8")
    assert result.missing.sum() == 125
    assert result.target.sum() == 16459


@pytest.mark.parametrize("wrong", ["pool", "target", "duplicate"])
def test_audit_rejects_wrong_counts(wrong):
    m = pd.read_csv(TABLES / "monthly_ic.csv")
    t = book_rows(pd.read_csv(TABLES / "trades_base.csv"))
    if wrong == "pool":
        m.loc[0, "count"] -= 1
    elif wrong == "target":
        t.loc[0, "count"] -= 1
    else:
        t = pd.concat([t, t.iloc[:1]])
    with pytest.raises(ValueError):
        public_counts(m, t)


def test_rebuilt_book_keeps_old_third_place_and_breaks_ties_by_code():
    # Seven securities: ceil(20%) = 2 selected, ceil(30%) = 3 eligible to stay.
    scores = pd.DataFrame(
        [
            {"ym": month, "ts_code": ticker, **dict.fromkeys(MODELS, score)}
            for month, values in [
                (202001, [6, 5, 4, 3, 2, 1, 0]),
                (202002, [4, 1, 6, 5, 4, 2, 0]),
            ]
            for ticker, score in zip("ABCDEFG", values, strict=True)
        ]
    )
    out = rebuild_targets(scores.iloc[::-1])
    assert out[202002, "RF3_standard"] == {"C", "D"}
    assert out[202002, "RF3_buffer"] == {"C", "A"}
    # With six stocks both cutoffs are two, so third place is no longer retained.
    six = rebuild_targets(scores[scores.ts_code != "G"])
    assert six[202002, "RF3_buffer"] == {"C", "D"}
