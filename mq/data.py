"""Generated sample market data for 4 fictional Canadian trading venues.

Nothing here is real exchange data, and the venues and fees are illustrative, not any
exchange's actual price list. Known effects are built in so the analysis can be checked:

- Venue B is an inverted (taker-maker) lit book. On FEE_CHANGE_DAY it raises its taker
  rebate, so takers send it more flow and its market share should rise.
- Passive orders on the inverted venue fill more often (takers like the rebate) but
  suffer more adverse selection (worse markouts), so "fill rate" alone misleads.
- The dark midpoint book gives price improvement but fills less often.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

TICK = 0.01
DAYS = 20
FEE_CHANGE_DAY = 10            # first day of the new Venue B fee schedule (0-based)
MINUTES = 390                  # 9:30 to 16:00
START = pd.Timestamp("2026-10-05")

# fees in CAD per share; positive = venue charges, negative = venue pays a rebate (illustrative)
VENUES = pd.DataFrame([
    ("A", "Venue A", "lit", "maker-taker", -0.0014, 0.0016),
    ("B", "Venue B", "lit", "inverted",     0.0010, -0.0006),
    ("C", "Venue C", "lit", "maker-taker", -0.0012, 0.0015),
    ("D", "Venue D", "dark", "midpoint",    0.0010, 0.0010),
], columns=["venue_id", "venue", "book", "fee_model", "maker_fee", "taker_fee"])
B_TAKER_REBATE_AFTER = -0.0010

# share of marketable (taker) volume by venue, before and after the fee change
TAKE_SHARE = {"before": [0.52, 0.12, 0.24, 0.12], "after": [0.47, 0.19, 0.22, 0.12]}

SECTORS = ["Financials", "Energy", "Materials", "Industrials", "Technology"]


def symbols(seed: int = 3, n: int = 20) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    tiers = np.array(["high"] * 6 + ["mid"] * 8 + ["low"] * 6)
    return pd.DataFrame({
        "symbol": [f"SYM{i:02d}" for i in range(n)],
        "sector": rng.choice(SECTORS, size=n),
        "liquidity_tier": tiers[:n],
        "start_price": np.round(rng.uniform(8, 120, size=n), 2),
    })


def _days() -> list[pd.Timestamp]:
    return list(pd.bdate_range(START, periods=DAYS))


def quotes(sym: pd.DataFrame, seed: int = 5) -> pd.DataFrame:
    """One NBBO snapshot per symbol per minute: midpoint, spread (ticks) and displayed depth."""
    rng = np.random.default_rng(seed)
    spread_ticks = {"high": 1.2, "mid": 2.5, "low": 5.0}
    depth = {"high": 6000, "mid": 2500, "low": 900}
    frames = []
    for s in sym.itertuples():
        n = DAYS * MINUTES
        vol = 0.0006 if s.liquidity_tier == "high" else 0.0009
        mid = s.start_price * np.exp(np.cumsum(rng.normal(0, vol, n)))
        spr = np.maximum(1, np.round(rng.gamma(4, spread_ticks[s.liquidity_tier] / 4, n))) * TICK
        frames.append(pd.DataFrame({
            "symbol": s.symbol,
            "day": np.repeat(np.arange(DAYS), MINUTES),
            "minute": np.tile(np.arange(MINUTES), DAYS),
            "mid": np.round(mid, 4),
            "spread": np.round(spr, 2),
            "bid_size": rng.poisson(depth[s.liquidity_tier], n),
            "ask_size": rng.poisson(depth[s.liquidity_tier], n),
        }))
    q = pd.concat(frames, ignore_index=True)
    days = _days()
    q["date"] = [days[d].date().isoformat() for d in q["day"]]
    return q


def trades(sym: pd.DataFrame, q: pd.DataFrame, seed: int = 7) -> pd.DataFrame:
    """Prints: lit trades at the touch (bid or ask), dark trades at the midpoint."""
    rng = np.random.default_rng(seed)
    rate = {"high": 6.0, "mid": 2.5, "low": 0.8}  # trades per minute
    tier = sym.set_index("symbol")["liquidity_tier"]
    counts = rng.poisson(q["symbol"].map(tier).map(rate).to_numpy())
    idx = np.repeat(np.arange(len(q)), counts)
    t = q.iloc[idx][["symbol", "day", "date", "minute", "mid", "spread"]].reset_index(drop=True)
    n = len(t)
    after = t["day"].to_numpy() >= FEE_CHANGE_DAY
    venue_ids = VENUES["venue_id"].to_numpy()
    v = np.where(after, rng.choice(venue_ids, n, p=TAKE_SHARE["after"]), rng.choice(venue_ids, n, p=TAKE_SHARE["before"]))
    side = rng.choice(["buy", "sell"], n)
    sign = np.where(side == "buy", 1, -1)
    dark = v == "D"
    price = np.where(dark, t["mid"], t["mid"] + sign * t["spread"] / 2)
    qty = rng.choice([100, 200, 300, 500, 1000, 2000], n, p=[0.35, 0.2, 0.15, 0.15, 0.1, 0.05])
    t["venue_id"] = v
    t["aggressor_side"] = side
    t["price"] = np.round(price, 4)
    t["quantity"] = qty
    t.insert(0, "trade_id", np.arange(n))
    return t.drop(columns=["spread"])


CLIENTS = pd.DataFrame([
    ("C1", "Pension fund", {"A": 0.40, "B": 0.40, "C": 0.10, "D": 0.10}),
    ("C2", "Asset manager", {"A": 0.45, "B": 0.10, "C": 0.30, "D": 0.15}),
    ("C3", "Dealer desk", {"A": 0.30, "B": 0.15, "C": 0.25, "D": 0.30}),
], columns=["client_id", "client_type", "routing_weights"])

FILL_PROB = {"A": 0.55, "B": 0.78, "C": 0.52, "D": 0.30}   # passive child orders
ADVERSE = {"A": 0.20, "B": 0.55, "C": 0.20, "D": 0.05}     # extra move against the maker, in half-spreads


def child_orders(sym: pd.DataFrame, q: pd.DataFrame, seed: int = 9, per_client_day: int = 400) -> pd.DataFrame:
    """Passive child orders posted by 3 institutional clients, with fill and 5-minute markout."""
    rng = np.random.default_rng(seed)
    qi = q.set_index(["symbol", "day", "minute"])
    rows = []
    oid = 0
    for c in CLIENTS.itertuples():
        venues, w = zip(*c.routing_weights.items())
        for d in range(DAYS):
            n = per_client_day
            ss = rng.choice(sym["symbol"], n)
            mins = rng.integers(0, MINUTES - 5, n)
            vs = rng.choice(venues, n, p=w)
            sides = rng.choice(["buy", "sell"], n)
            qtys = rng.choice([100, 200, 300, 500, 1000], n)
            for s, m, v, sd, qty in zip(ss, mins, vs, sides, qtys):
                row = qi.loc[(s, d, m)]
                sign = 1 if sd == "buy" else -1
                filled = rng.random() < FILL_PROB[v]
                px = row["mid"] if v == "D" else row["mid"] - sign * row["spread"] / 2
                mid5 = qi.loc[(s, d, m + 5), "mid"]
                # adverse selection: when a passive order fills, price tends to keep moving against it
                if filled:
                    mid5 = mid5 - sign * ADVERSE[v] * row["spread"] / 2 * rng.uniform(0.5, 1.5)
                rows.append((oid, c.client_id, d, s, v, sd, int(qty), bool(filled), round(px, 4),
                             round(float(row["mid"]), 4), round(float(mid5), 4)))
                oid += 1
    o = pd.DataFrame(rows, columns=["order_id", "client_id", "day", "symbol", "venue_id", "side", "quantity",
                                    "filled", "limit_price", "mid_at_entry", "mid_after_5min"])
    days = _days()
    o["date"] = [days[d].date().isoformat() for d in o["day"]]
    return o
