"""Load only the reconciled development panel."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from Code.forward_fit import KEY, X, Y
from tools.models.evaluate import MODELS
from tools.models.fit import BASE, panel

ROOT = Path("output/report")
EVAL = Path(".private/models/eval01")
B = BASE / "refit/base"


def load():
    dest = Path(sys.argv[1])
    if not __debug__ or not dest.resolve().is_relative_to(Path(".private").resolve()):
        raise ValueError("Use checked mode and private destination")
    dest.mkdir()
    p = panel(BASE)
    v = p[p.ym >= "202001"].reset_index(drop=True)
    s = pd.read_parquet(EVAL / "scores.parquet")
    assert v[KEY].equals(s[KEY]) and len(v) == 82228 and v[Y].count() == 82103
    assert v.ym.max() == "202212" and np.isfinite(s[MODELS]).all().all()
    v[MODELS] = s[MODELS]
    assert np.isfinite(v[X]).all().all()
    return dest, p, v
