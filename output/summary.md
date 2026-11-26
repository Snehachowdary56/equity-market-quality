# Results (generated sample data: fictional venues, symbols and clients)

Data: 474,677 trades, 156,000 NBBO snapshots and 24,000 client child orders over 20 trading days, 20 symbols, 4 venues.

## Venue monitoring: effect of the inverted venue's fee change (day 11)
| Venue | Book | Fee model | Share before | Share after | Change |
|---|---|---|---|---|---|
| Venue A | lit | maker-taker | 51.8% | 46.9% | -4.9 pts |
| Venue B | lit | inverted | 12.0% | 19.0% | +7.0 pts |
| Venue C | lit | maker-taker | 24.1% | 22.0% | -2.1 pts |
| Venue D | dark | midpoint | 12.0% | 12.1% | +0.1 pts |

## Market quality
- Quoted spread: 1.8 bps (high liquidity), 7.7 bps (mid), 12.2 bps (low).
- Displayed depth at the NBBO: CAD 449,946 (high) to CAD 67,102 (low) per side.
- Lit vs dark: dark midpoint book has 12.1% of traded value; a dark fill saves the taker 2.3 bps versus crossing the lit spread.

## Routing efficiency and post-trade (passive child orders, 5-minute markout)
| Venue | Fill rate | Realized spread | Fee (negative = rebate) | Net capture per fill |
|---|---|---|---|---|
| Venue A (maker-taker) | 55.5% | 2.89 bps | -0.33 bps | 3.22 bps |
| Venue B (inverted) | 77.9% | 1.92 bps | +0.24 bps | 1.68 bps |
| Venue C (maker-taker) | 51.7% | 3.49 bps | -0.28 bps | 3.77 bps |
| Venue D (midpoint) | 29.9% | -0.20 bps | +0.24 bps | -0.44 bps |

- The inverted venue fills most often (77.9%) but keeps the least per fill: 1.68 bps vs 3.41 bps on maker-taker venues (difference -1.73 bps, p < 0.001). Fill rate alone would pick the wrong venue.
- Client C1 sends 39% of passive orders to the inverted venue. Moving that share to the maker-taker venues raises net capture by 0.78 bps per fill but lowers its fill rate by 9.0 pts: a trade-off to discuss with the client, not an automatic switch.
