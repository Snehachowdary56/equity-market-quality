# Build the self-serve Tableau dashboard (Tableau Public, free)

1. Run `python -m mq` so the `tableau/` folder has fresh CSV files.
2. Open Tableau Public → **Connect → Text file** → `tableau/trading_activity_daily.csv`.
3. Add `venue_share_daily.csv`, `routing_by_venue.csv` and `client_scorecard.csv` as more data sources.

## Sheets

| Sheet | Build |
|---|---|
| Venue share over time | `venue_share_daily`: Columns `date` (exact date), Rows `share_of_value`, Color `venue`. Add a reference line on 2026-10-19 labelled "Venue B fee change". |
| Activity by sector | `trading_activity_daily`: Rows `sector`, Columns SUM(`value`), Color `book` (lit vs dark). Filters: `liquidity_tier`, `venue`, `date`. |
| Routing scorecard | `routing_by_venue`: Columns `fill_rate`, Rows `net_capture_bps`, one mark per `venue`, Label `venue`. Shows the fill rate vs net capture trade-off. |
| Client view | `client_scorecard`: a table of fill rate and net capture now vs the alternative route, per client. |

## Dashboard

Put the four sheets on one dashboard, use the `venue` and `liquidity_tier` filters on all sheets
(**Apply to worksheets → All using this data source**), and publish to Tableau Public. Add the link to this README.
