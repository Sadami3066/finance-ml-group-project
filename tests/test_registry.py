import json
from graphlib import CycleError

import pytest

from tools.tasks import SOURCE, check, validate


def test_experiment_scope_and_ready_state():
    rows = check()
    for row in rows:
        if row["ready"]:
            assert not row["waiting"] and row["status"] == "计划"


@pytest.mark.parametrize("problem", ["cycle", "unknown", "missing", "proof", "html"])
def test_reject_bad_task_index(problem):
    rows = json.loads(SOURCE.read_text(encoding="utf-8"))
    if problem == "cycle":
        rows[0]["needs"] = [rows[1]["id"]]
        rows[1]["needs"] = [rows[0]["id"]]
    elif problem == "unknown":
        rows[0]["needs"] = ["Z99"]
    elif problem == "missing":
        rows = [r for r in rows if r["experiment"] != "M2"]
    elif problem == "proof":
        rows[0].update(status="已完成", evidence="")
    else:
        rows[0]["title"] = "<script>"
    with pytest.raises((CycleError, ValueError)):
        validate(rows)
