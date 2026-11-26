"""Market quality, venue monitoring, lit vs dark, and routing / post-trade analytics."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import B_TAKER_REBATE_AFTER, FEE_CHANGE_DAY, VENUES


def market_share(trades: pd.DataFrame) -> pd.DataFrame:
    """Daily share of traded value by venue."""
    t = trades.assign(value=trades["price"] * trades["quantity"])
    daily = t.pivot_table(index="date", columns="venue_id", values="value", aggfunc="sum", fill_value=0)
    return daily.div(daily.sum(axis=1), axis=0).reset_index()


def share_shift(trades: pd.DataFrame) -> pd.DataFrame:
    """Average share of traded value per venue before vs after the Venue B fee change."""
    t = trades.assign(value=trades["price"] * trades["quantity"],
                      period=np.where(trades["day"] >= FEE_CHANGE_DAY, "after", "before"))
    g = t.groupby(["period", "venue_id"])["value"].sum().unstack(0)
    g = g / g.sum()
    g["change_pts"] = (g["after"] - g["before"]) * 100
    return g[["before", "after", "change_pts"]].reset_index().merge(VENUES[["venue_id", "venue", "book", "fee_model"]])


def quoted_spreads(quotes: pd.DataFrame, symbols: pd.DataFrame) -> pd.DataFrame:
    """Time-weighted quoted spread (bps) and displayed depth at the NBBO, by liquidity tier."""
    q = quotes.merge(symbols[["symbol", "liquidity_tier"]])
    q["spread_bps"] = q["spread"] / q["mid"] * 1e4
    q["depth_value"] = (q["bid_size"] + q["ask_size"]) / 2 * q["mid"]
    out = q.groupby("liquidity_tier").agg(quoted_spread_bps=("spread_bps", "mean"),
                                          avg_spread_ticks=("spread", lambda s: (s / 0.01).mean()),
                                          depth_at_nbbo_cad=("depth_value", "mean"))
    return out.reindex(["high", "mid", "low"]).reset_index()


def effective_spreads(trades: pd.DataFrame, symbols: pd.DataFrame) -> pd.DataFrame:
    """Effective spread = 2 x |price - mid| / mid, in bps, by venue (volume-weighted)."""
    t = trades.merge(symbols[["symbol", "liquidity_tier"]])
    t["eff_bps"] = 2 * (t["price"] - t["mid"]).abs() / t["mid"] * 1e4
    t["value"] = t["price"] * t["quantity"]
    g = t.groupby("venue_id").apply(lambda x: pd.Series({
        "trades": len(x), "shares": int(x["quantity"].sum()),
        "effective_spread_bps": np.average(x["eff_bps"], weights=x["value"]),
        "avg_trade_size": x["quantity"].mean()}), include_groups=False)
    return g.reset_index().merge(VENUES[["venue_id", "venue", "book"]])


def lit_vs_dark(trades: pd.DataFrame) -> pd.DataFrame:
    """Dark share and price improvement: dark trades at the midpoint save half the spread."""
    t = trades.merge(VENUES[["venue_id", "book"]])
    t["value"] = t["price"] * t["quantity"]
    g = t.groupby("book").agg(trades=("trade_id", "size"), value=("value", "sum"), avg_size=("quantity", "mean"))
    g["share_of_value"] = g["value"] / g["value"].sum()
    return g.reset_index()


def fee_per_share(venue_id: str, passive: bool, after_change: bool) -> float:
    v = VENUES.set_index("venue_id").loc[venue_id]
    if not passive:
        return B_TAKER_REBATE_AFTER if (venue_id == "B" and after_change) else float(v["taker_fee"])
    return float(v["maker_fee"])


def routing(orders: pd.DataFrame) -> pd.DataFrame:
    """Post-trade assessment of passive child orders, by venue.

    - fill rate: share of child orders that filled
    - realized spread (bps, 5-minute markout): mid 5 minutes after the fill vs the fill price, signed for the
      client. A passive fill starts with half the spread in hand; adverse selection takes some of it back.
    - fee (bps): maker fee (positive) or rebate (negative)
    - net capture (bps) = realized spread - fee. Higher is better.
    """
    o = orders.copy()
    sign = np.where(o["side"] == "buy", 1, -1)
    o["realized_spread_bps"] = sign * (o["mid_after_5min"] - o["limit_price"]) / o["limit_price"] * 1e4
    fees = VENUES.set_index("venue_id")["maker_fee"]
    o["fee_bps"] = o["venue_id"].map(fees) / o["limit_price"] * 1e4
    o["net_capture_bps"] = o["realized_spread_bps"] - o["fee_bps"]
    f = o[o["filled"]]
    g = o.groupby("venue_id").agg(child_orders=("order_id", "size"), fill_rate=("filled", "mean"))
    m = f.groupby("venue_id").agg(fills=("order_id", "size"), realized_spread_bps=("realized_spread_bps", "mean"),
                                  fee_bps=("fee_bps", "mean"), net_capture_bps=("net_capture_bps", "mean"),
                                  se_bps=("net_capture_bps", lambda x: x.std() / np.sqrt(len(x))))
    return g.join(m).reset_index().merge(VENUES[["venue_id", "venue", "book", "fee_model"]])


def inverted_vs_maker_taker(orders: pd.DataFrame) -> dict:
    """Welch t-test: net capture of fills on the inverted venue vs the maker-taker lit venues."""
    from scipy import stats
    o = orders[orders["filled"]].copy()
    sign = np.where(o["side"] == "buy", 1, -1)
    fees = VENUES.set_index("venue_id")["maker_fee"]
    o["net"] = (sign * (o["mid_after_5min"] - o["limit_price"]) - o["venue_id"].map(fees)) / o["limit_price"] * 1e4
    inv, mt = o[o["venue_id"] == "B"]["net"], o[o["venue_id"].isin(["A", "C"])]["net"]
    t = stats.ttest_ind(inv, mt, equal_var=False)
    return {"inverted_bps": float(inv.mean()), "maker_taker_bps": float(mt.mean()),
            "difference_bps": float(inv.mean() - mt.mean()), "p_value": float(t.pvalue)}


def client_scorecard(orders: pd.DataFrame) -> pd.DataFrame:
    """Per institutional client: routing mix, fill rate and net capture per fill, and the same if the
    inverted-venue share were moved to the maker-taker lit venues (A and C, pro rata)."""
    r = routing(orders).set_index("venue_id")
    out = []
    for cid, g in orders.groupby("client_id"):
        mix = g["venue_id"].value_counts(normalize=True).reindex(r.index, fill_value=0)

        def score(m):
            fill = (m * r["fill_rate"]).sum()
            cap = (m * r["fill_rate"] / fill * r["net_capture_bps"]).sum()
            return fill, cap

        fill, cap = score(mix)
        alt = mix.copy()
        ac = alt[["A", "C"]].sum()
        moved = alt["B"]
        alt["A"] += moved * alt["A"] / ac
        alt["C"] += moved * alt["C"] / ac
        alt["B"] = 0
        alt_fill, alt_cap = score(alt)
        out.append({"client_id": cid, "share_inverted_venue": mix["B"], "fill_rate": fill, "net_capture_bps": cap,
                    "alt_fill_rate": alt_fill, "alt_net_capture_bps": alt_cap,
                    "capture_gain_bps": alt_cap - cap, "fill_rate_change_pts": (alt_fill - fill) * 100})
    return pd.DataFrame(out)


def dark_price_improvement(trades: pd.DataFrame, quotes: pd.DataFrame) -> float:
    """Average bps a taker saves by trading at the dark midpoint instead of crossing the lit spread."""
    d = trades[trades["venue_id"] == "D"].merge(quotes[["symbol", "day", "minute", "spread"]], on=["symbol", "day", "minute"])
    return float((d["spread"] / 2 / d["price"] * 1e4).mean())
