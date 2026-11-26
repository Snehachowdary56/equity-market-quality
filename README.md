# Canadian Equity Market Quality Analytics

Market quality, venue monitoring and order-routing analytics for a multi-venue equity market, in **SQL**,
**Python (pandas, NumPy)**, **Excel** and **Tableau**-ready extracts.

> **Data note:** all data is **generated sample data**: 20 fictional symbols, 4 fictional venues with
> illustrative fees, and 3 fictional institutional clients. It is not exchange data and the fees are not any
> marketplace's price list. Known effects are built in so the analysis can be checked.

## Questions it answers

| Question | Method | Result (sample data) |
|---|---|---|
| Did the inverted venue's fee change move market share? | Daily share of traded value by venue, before vs after | Inverted venue **12.0% → 19.0%** (+7.0 pts), taken mostly from the largest maker-taker venue |
| How good is market quality? | Quoted spread, displayed depth at the NBBO, effective spread by venue and liquidity tier | Spreads 1.8 bps (high liquidity) to 12.2 bps (low); depth CAD 450K to 67K per side |
| What does dark trading give takers? | Lit vs dark share; price improvement at the midpoint | Dark is 12.1% of value; a dark fill saves 2.3 bps vs crossing the lit spread |
| Which venue is best for passive orders? | Post-trade: fill rate, 5-minute markout (realized spread), fees, net capture | Inverted venue fills most (77.9%) but keeps least per fill: **1.68 vs 3.41 bps** on maker-taker venues (p < 0.001) |
| What should we tell a client? | Client scorecard with an alternative routing mix | Client C1 (39% to the inverted venue): moving that flow gains 0.78 bps per fill but costs 9.0 pts of fill rate: a trade-off to discuss |

Full numbers: [`output/summary.md`](output/summary.md). Concepts in plain language: [`docs/MARKET_STRUCTURE.md`](docs/MARKET_STRUCTURE.md).

## Data model (SQLite, `output/market.db`)

```
venues (4) ─┐                       ┌─ symbols (20: sector, liquidity tier)
            ├── trades (≈475K) ─────┤
            │                       └─ quotes (156K NBBO snapshots: mid, spread, depth)
            └── child_orders (24K) ── clients (3)
```

| Query | What it does |
|---|---|
| `sql/venue_market_share.sql` | Joins trades to venues; daily share of value with a window function |
| `sql/effective_spread_by_tier.sql` | Joins trades, symbols and venues; value-weighted effective spread |
| `sql/client_routing_post_trade.sql` | Joins child orders, clients and venues; fill rate and net capture per client and venue |

Tests check that the SQL results match the Python results.

## Outputs

- `output/market_quality_report.xlsx`: 9 sheets with charts (venue share over time, routing by venue) and a
  **Lookup** sheet of live formulas (SUMIFS, INDEX/MATCH, MAXIFS, share of total) over the data sheet.
- `tableau/*.csv`: extracts for a self-serve Tableau dashboard (see [`docs/TABLEAU.md`](docs/TABLEAU.md)).
- `output/summary.md`: the results above, regenerated on every run.

## Run it (Windows Command Prompt)

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest -q
python -m mq
```

`pytest -q` should show **13 passed**. `python -m mq` takes about 10 seconds and writes `output/` and `tableau/`.
Query the database with `sqlite3 output\market.db < sql\venue_market_share.sql` or DB Browser for SQLite.
