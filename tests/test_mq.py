import sqlite3

import numpy as np
import pandas as pd
import pytest

from mq import analytics as a
from mq import data
from mq.__main__ import build


@pytest.fixture(scope="module")
def d():
    s = data.symbols()
    q = data.quotes(s)
    return s, q, data.trades(s, q), data.child_orders(s, q, per_client_day=150)


@pytest.fixture(scope="module")
def res(tmp_path_factory):
    base = tmp_path_factory.mktemp("run")
    return build(base / "output", base / "tableau"), base


def test_reproducible():
    s = data.symbols()
    q = data.quotes(s)
    assert data.trades(s, q, seed=1).equals(data.trades(s, q, seed=1))


def test_quotes_valid(d):
    _, q, _, _ = d
    assert (q["spread"] >= 0.01 - 1e-9).all()
    assert (q["mid"] > 0).all()


def test_lit_trades_at_touch_dark_at_mid(d):
    _, _, t, _ = d
    dark = t[t["venue_id"] == "D"]
    assert np.allclose(dark["price"], dark["mid"], atol=1e-4)
    lit = t[t["venue_id"] != "D"]
    buys = lit[lit["aggressor_side"] == "buy"]
    assert (buys["price"] > buys["mid"]).all()


def test_shares_sum_to_one(d):
    _, _, t, _ = d
    sh = a.market_share(t).drop(columns="date")
    assert np.allclose(sh.sum(axis=1), 1)


def test_fee_change_moves_share_to_inverted_venue(d):
    _, _, t, _ = d
    s = a.share_shift(t).set_index("venue_id")
    assert s.loc["B", "change_pts"] > 4
    assert abs(s.loc["D", "change_pts"]) < 1.5


def test_spreads_widen_as_liquidity_falls(d):
    s, q, _, _ = d
    qs = a.quoted_spreads(q, s).set_index("liquidity_tier")["quoted_spread_bps"]
    assert qs["high"] < qs["mid"] < qs["low"]


def test_dark_has_zero_effective_spread(d):
    s, _, t, _ = d
    e = a.effective_spreads(t, s).set_index("venue_id")
    assert e.loc["D", "effective_spread_bps"] == pytest.approx(0, abs=1e-6)
    assert e.loc["A", "effective_spread_bps"] > 0


def test_inverted_fills_more_but_captures_less(res):
    r = res[0]["routing"].set_index("venue_id")
    assert r["fill_rate"].idxmax() == "B"
    it = res[0]["inv_test"]
    assert it["difference_bps"] < 0 and it["p_value"] < 0.01


def test_client_tradeoff(res):
    c = res[0]["clients"].set_index("client_id")
    assert c.loc["C1", "capture_gain_bps"] > 0
    assert c.loc["C1", "fill_rate_change_pts"] < 0


def test_fee_lookup():
    assert a.fee_per_share("B", passive=False, after_change=True) == data.B_TAKER_REBATE_AFTER
    assert a.fee_per_share("A", passive=True, after_change=False) < 0  # maker rebate


def test_sql_share_matches_python(res):
    r, base = res
    with sqlite3.connect(base / "output" / "market.db") as con:
        sql = pd.read_sql(open("sql/venue_market_share.sql").read(), con)
    py = r["share_daily"].melt(id_vars="date", var_name="venue_id", value_name="share") \
        .merge(data.VENUES[["venue_id", "venue"]])
    m = sql.merge(py, on=["date", "venue"])
    assert len(m) == len(sql) > 0
    assert np.allclose(m["share_of_value"], m["share"], atol=1e-4)


def test_sql_post_trade_runs(res):
    _, base = res
    with sqlite3.connect(base / "output" / "market.db") as con:
        sql = pd.read_sql(open("sql/client_routing_post_trade.sql").read(), con)
        eff = pd.read_sql(open("sql/effective_spread_by_tier.sql").read(), con)
    assert len(sql) == 12
    assert set(eff["liquidity_tier"]) == {"high", "mid", "low"}


def test_tableau_extracts(res):
    _, base = res
    for f in ["venue_share_daily.csv", "trading_activity_daily.csv", "routing_by_venue.csv", "client_scorecard.csv"]:
        assert len(pd.read_csv(base / "tableau" / f)) > 0
