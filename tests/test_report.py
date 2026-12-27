import pytest

from tools import report_check


def test_public_results():
    report_check.verify()


@pytest.mark.parametrize("ym", ["202001", "202301"])
def test_missing_month_cannot_be_replaced(ym):
    rows = report_check.read("study/primary.csv")
    rows[-1]["ym"] = ym
    with pytest.raises(ValueError, match="development month"):
        report_check.monthly(rows)


def test_reject_misreported_joint_wins(monkeypatch):
    read = report_check.read

    def edited(file):
        rows = read(file)
        if file == "study/review.csv":
            rows[0]["both"] = "36"
        return rows

    monkeypatch.setattr(report_check, "read", edited)
    with pytest.raises(ValueError, match="Unexpected difference"):
        report_check.verify()
