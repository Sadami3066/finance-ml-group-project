"""One opening auction. Callers supply as-of permissions and event-adjusted marks."""

import math
from dataclasses import dataclass

import numpy as np


@dataclass
class Fill:
    quantity: np.ndarray
    cash: float
    purchases: np.ndarray
    sales: np.ndarray
    blocked_buy: int
    blocked_sell: int
    fees: float


def targets(scores, old, buffer):
    """Input order is ascending permanent ID. Ineligible names are absent."""
    if not len(scores) or not np.isfinite(scores).all() or len(old) != len(scores):
        raise ValueError("Invalid score slice")
    if np.ptp(scores) == 0:
        return None
    order = np.argsort(-scores, kind="stable")
    k = math.ceil(len(order) * 0.2)
    if not buffer:
        return order[:k]
    top = order[: math.ceil(len(order) * 0.3)]
    retained = top[old[top] > 0][:k]
    return np.r_[retained, order[~np.isin(order, retained)][: k - len(retained)]]


def nav(q, marks, cash, receivable=0.0):
    live = q > 0
    if (
        not np.isfinite(q).all()
        or (q < 0).any()
        or not np.isfinite([cash, receivable]).all()
        or min(cash, receivable) < 0
        or not np.isfinite(marks[live]).all()
        or (marks[live] <= 0).any()
    ):
        raise ValueError("Unresolved position or cash")
    return cash + receivable + q[live] @ marks[live]


def auction(q, price, cash, eligible, target, buy_ok, sellable, fee, receivable=0.0):
    """Share amounts. Nontradable stocks use valuation marks for NAV only."""
    pre = nav(q, price, cash, receivable)
    if (
        not 0 <= fee < 1
        or not np.isfinite(sellable).all()
        or (sellable < 0).any()
        or (sellable > q).any()
        or buy_ok.dtype != bool
        or eligible.dtype != bool
    ):
        raise ValueError("Invalid permission")
    mark = np.where(np.isfinite(price) & (price > 0), price, 0.0)
    value = q * mark
    if target is None:
        want = value * eligible
    else:
        if (
            not len(target)
            or len(np.unique(target)) != len(target)
            or min(target) < 0
            or max(target) >= len(q)
            or not eligible[target].all()
            or (mark[target] <= 0).any()
        ):
            raise ValueError("Invalid or unpriced target")
        want = np.zeros(len(q))
        want[target] = pre / len(target)
    need = np.maximum(value - want, 0.0)
    sold = np.minimum(need, sellable * mark)
    cash += sold.sum() * (1 - fee)
    request = np.maximum(want - value, 0.0)
    gap = request * buy_ok
    cost = gap.sum() * (1 + fee)
    bought = gap * min(1.0, cash / cost) if cost else gap
    cash -= bought.sum() * (1 + fee)
    units = q + np.divide(bought - sold, mark, out=np.zeros(len(q)), where=mark > 0)
    units[(want == 0) & (sellable == q)] = 0.0
    fees = (sold.sum() + bought.sum()) * fee
    if cash < -1e-11 or (units < -1e-11).any() or (sold * bought > 0).any():
        raise ValueError("Invalid fill")
    units = np.maximum(units, 0.0)
    cash = max(0.0, cash)
    if not math.isclose(
        nav(units, mark, cash, receivable), pre - fees, abs_tol=1e-11, rel_tol=1e-11
    ):
        raise ValueError("NAV mismatch")
    return Fill(
        units,
        cash,
        bought,
        sold,
        int(((request > 0) & ~buy_ok).sum()),
        int((need - sold > 1e-12).sum()),
        fees,
    )


@dataclass(frozen=True)
class Entitlement:
    """Single mandatory event fixture, not an exchange event feed."""

    shares: float
    mark: float
    receivable: float

    def convert(self, ratio, dividend=0.0):
        if (
            not np.isfinite(
                [ratio, dividend, self.mark, self.shares, self.receivable]
            ).all()
            or ratio <= 0
            or not 0 <= dividend < self.mark
            or min(self.shares, self.receivable) < 0
        ):
            raise ValueError("Unresolved action")
        return Entitlement(
            self.shares * ratio,
            (self.mark - dividend) / ratio,
            self.receivable + self.shares * dividend,
        )

    def pay(self, cash):
        return Entitlement(self.shares, self.mark, 0.0), cash + self.receivable
