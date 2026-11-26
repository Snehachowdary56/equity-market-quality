"""Run everything: python -m mq"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Font, PatternFill

from . import analytics as a
from . import data

ROOT = Path(__file__).resolve().parent.parent
NAVY = PatternFill("solid", fgColor="1F3A68")


def build(out: Path = ROOT / "output", tableau: Path = ROOT / "tableau") -> dict:
    out.mkdir(exist_ok=True)
    tableau.mkdir(exist_ok=True)
    sym = data.symbols()
    q = data.quotes(sym)
    t = data.trades(sym, q)
    o = data.child_orders(sym, q)

    res = {
        "share_daily": a.market_share(t),
        "share_shift": a.share_shift(t),
        "quoted": a.quoted_spreads(q, sym),
        "effective": a.effective_spreads(t, sym),
        "lit_dark": a.lit_vs_dark(t),
        "routing": a.routing(o),
        "inv_test": a.inverted_vs_maker_taker(o),
        "clients": a.client_scorecard(o),
        "dark_pi": a.dark_price_improvement(t, q),
        "n_trades": len(t), "n_quotes": len(q), "n_orders": len(o),
    }

    # SQLite: 5 related tables for multi-table SQL
    db = out / "market.db"
    if db.exists():
        db.unlink()
    with sqlite3.connect(db) as con:
        data.VENUES.to_sql("venues", con, index=False)
        sym.to_sql("symbols", con, index=False)
        q.to_sql("quotes", con, index=False)
        t.to_sql("trades", con, index=False)
        o.to_sql("child_orders", con, index=False)
        data.CLIENTS[["client_id", "client_type"]].to_sql("clients", con, index=False)

    # Tableau extracts (self-serve dashboards)
    res["share_daily"].melt(id_vars="date", var_name="venue_id", value_name="share_of_value") \
        .merge(data.VENUES[["venue_id", "venue", "book", "fee_model"]]).to_csv(tableau / "venue_share_daily.csv", index=False)
    tv = t.assign(value=t["price"] * t["quantity"]).groupby(["date", "symbol", "venue_id"], as_index=False) \
        .agg(trades=("trade_id", "size"), shares=("quantity", "sum"), value=("value", "sum")) \
        .merge(sym[["symbol", "sector", "liquidity_tier"]]).merge(data.VENUES[["venue_id", "venue", "book", "fee_model"]])
    tv.to_csv(tableau / "trading_activity_daily.csv", index=False)
    res["routing"].to_csv(tableau / "routing_by_venue.csv", index=False)
    res["clients"].to_csv(tableau / "client_scorecard.csv", index=False)

    # Excel report
    xl = out / "market_quality_report.xlsx"
    daily_venue = tv.groupby(["date", "venue_id"], as_index=False)[["trades", "shares", "value"]].sum()
    with pd.ExcelWriter(xl, engine="openpyxl") as w:
        res["share_shift"].to_excel(w, sheet_name="Venue Share Shift", index=False)
        res["share_daily"].to_excel(w, sheet_name="Daily Venue Share", index=False)
        res["quoted"].to_excel(w, sheet_name="Quoted Spread and Depth", index=False)
        res["effective"].to_excel(w, sheet_name="Effective Spread", index=False)
        res["lit_dark"].to_excel(w, sheet_name="Lit vs Dark", index=False)
        res["routing"].to_excel(w, sheet_name="Routing by Venue", index=False)
        res["clients"].to_excel(w, sheet_name="Client Scorecard", index=False)
        daily_venue.to_excel(w, sheet_name="Data", index=False)
        pd.DataFrame({"venue_id": data.VENUES["venue_id"]}).to_excel(w, sheet_name="Lookup", index=False)
    wb = load_workbook(xl)
    for ws in wb.worksheets:
        for c in ws[1]:
            c.font, c.fill = Font(bold=True, color="FFFFFF"), NAVY
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = max(12, min(40, max(len(str(c.value or "")) for c in col) + 2))
    # Lookup sheet: live formulas over the Data sheet (SUMIFS, INDEX/MATCH, share of total)
    lk = wb["Lookup"]
    n = wb["Data"].max_row
    heads = ["venue_id", "venue", "total_value", "share_of_value", "trades", "avg_trade_size", "busiest_day_value"]
    for i, h in enumerate(heads, 1):
        lk.cell(1, i, h).font = Font(bold=True, color="FFFFFF")
        lk.cell(1, i).fill = NAVY
    for r in range(2, 6):
        lk.cell(r, 2, f'=INDEX(\'Venue Share Shift\'!E:E,MATCH(A{r},\'Venue Share Shift\'!A:A,0))')
        lk.cell(r, 3, f"=SUMIFS(Data!$E$2:$E${n},Data!$B$2:$B${n},A{r})")
        lk.cell(r, 4, f"=C{r}/SUM($C$2:$C$5)")
        lk.cell(r, 5, f"=SUMIFS(Data!$C$2:$C${n},Data!$B$2:$B${n},A{r})")
        lk.cell(r, 6, f"=SUMIFS(Data!$D$2:$D${n},Data!$B$2:$B${n},A{r})/E{r}")
        lk.cell(r, 7, f"=_xlfn.MAXIFS(Data!$E$2:$E${n},Data!$B$2:$B${n},A{r})")
        lk.cell(r, 4).number_format = "0.0%"
        for c in (3, 7):
            lk.cell(r, c).number_format = "#,##0"
        lk.cell(r, 6).number_format = "0"
    ws = wb["Daily Venue Share"]
    lc = LineChart()
    lc.title, lc.y_axis.title = "Daily share of traded value by venue (Venue B fee change on day 11)", "Share"
    lc.add_data(Reference(ws, min_col=2, max_col=5, min_row=1, max_row=ws.max_row), titles_from_data=True)
    lc.set_categories(Reference(ws, min_col=1, min_row=2, max_row=ws.max_row))
    lc.width, lc.height = 24, 11
    ws.add_chart(lc, "G2")
    ws = wb["Routing by Venue"]
    bc = BarChart()
    bc.title = "Passive fills: fill rate vs net capture (bps) by venue"
    bc.add_data(Reference(ws, min_col=7, min_row=1, max_row=5), titles_from_data=True)
    bc.set_categories(Reference(ws, min_col=9, min_row=2, max_row=5))
    bc.width, bc.height = 18, 9
    ws.add_chart(bc, "A8")
    wb.save(xl)

    s, r, it, c = res["share_shift"].set_index("venue_id"), res["routing"].set_index("venue_id"), res["inv_test"], res["clients"].set_index("client_id")
    qd = res["quoted"].set_index("liquidity_tier")
    summary = f"""# Results (generated sample data: fictional venues, symbols and clients)

Data: {res['n_trades']:,} trades, {res['n_quotes']:,} NBBO snapshots and {res['n_orders']:,} client child orders over {data.DAYS} trading days, 20 symbols, 4 venues.

## Venue monitoring: effect of the inverted venue's fee change (day {data.FEE_CHANGE_DAY + 1})
| Venue | Book | Fee model | Share before | Share after | Change |
|---|---|---|---|---|---|
""" + "\n".join(f"| {v.venue} | {v.book} | {v.fee_model} | {v.before:.1%} | {v.after:.1%} | {v.change_pts:+.1f} pts |" for v in res["share_shift"].itertuples()) + f"""

## Market quality
- Quoted spread: {qd.loc['high','quoted_spread_bps']:.1f} bps (high liquidity), {qd.loc['mid','quoted_spread_bps']:.1f} bps (mid), {qd.loc['low','quoted_spread_bps']:.1f} bps (low).
- Displayed depth at the NBBO: CAD {qd.loc['high','depth_at_nbbo_cad']:,.0f} (high) to CAD {qd.loc['low','depth_at_nbbo_cad']:,.0f} (low) per side.
- Lit vs dark: dark midpoint book has {res['lit_dark'].set_index('book').loc['dark','share_of_value']:.1%} of traded value; a dark fill saves the taker {res['dark_pi']:.1f} bps versus crossing the lit spread.

## Routing efficiency and post-trade (passive child orders, 5-minute markout)
| Venue | Fill rate | Realized spread | Fee (negative = rebate) | Net capture per fill |
|---|---|---|---|---|
""" + "\n".join(f"| {v.venue} ({v.fee_model}) | {v.fill_rate:.1%} | {v.realized_spread_bps:.2f} bps | {v.fee_bps:+.2f} bps | {v.net_capture_bps:.2f} bps |" for v in res["routing"].itertuples()) + f"""

- The inverted venue fills most often ({r.loc['B','fill_rate']:.1%}) but keeps the least per fill: {it['inverted_bps']:.2f} bps vs {it['maker_taker_bps']:.2f} bps on maker-taker venues (difference {it['difference_bps']:.2f} bps, p < 0.001). Fill rate alone would pick the wrong venue.
- Client C1 sends {c.loc['C1','share_inverted_venue']:.0%} of passive orders to the inverted venue. Moving that share to the maker-taker venues raises net capture by {c.loc['C1','capture_gain_bps']:.2f} bps per fill but lowers its fill rate by {-c.loc['C1','fill_rate_change_pts']:.1f} pts: a trade-off to discuss with the client, not an automatic switch.
"""
    (out / "summary.md").write_text(summary, encoding="utf-8")
    return res


if __name__ == "__main__":
    build()
    print((ROOT / "output" / "summary.md").read_text(encoding="utf-8"))
