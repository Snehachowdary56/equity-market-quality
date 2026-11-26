# Market structure terms used in this project, in plain language

- **Venue (marketplace):** a place where orders meet, such as an exchange or an alternative trading system. Canada has several competing equity venues, so the same stock trades in many places.
- **Lit book:** orders are displayed, so everyone sees the best prices and sizes.
- **Dark book:** orders are not displayed. Many dark books trade at the **midpoint** of the best bid and offer, which gives **price improvement**.
- **NBBO (national best bid and offer):** the best bid and best offer across all lit venues.
- **Quoted spread:** offer minus bid. In bps: spread ÷ midpoint × 10,000. Smaller is better.
- **Depth:** how many shares are displayed at the best prices. More depth means large orders move the price less.
- **Liquidity:** how easily you can trade without moving the price: tight spreads plus deep books.
- **Effective spread:** 2 × |trade price − midpoint| ÷ midpoint. What a taker actually paid. A dark midpoint trade has an effective spread of 0.
- **Maker and taker:** a **maker** posts a resting order (adds liquidity); a **taker** sends an order that trades against it (removes liquidity).
- **Maker-taker pricing:** the venue pays makers a rebate and charges takers a fee. It attracts resting orders.
- **Inverted (taker-maker) pricing:** the venue charges makers and pays takers a rebate. Takers like it, so resting orders there **fill faster**, but they are more likely to be picked off just before the price moves (adverse selection).
- **Order routing:** deciding which venue each child order goes to. A smart order router weighs price, fill chance, fees and adverse selection.
- **Child order:** a small slice of a large client order.
- **Markout / realized spread:** where the midpoint is a few minutes after a fill, compared with the fill price. For a passive fill, it starts at half the spread and falls when the price moves against you.
- **Net capture:** realized spread minus the venue fee. The fair way to compare venues for passive orders.
- **Post-trade assessment:** checking, after the fact, how well orders were executed (fills, costs, markouts).
- **Market share:** a venue's share of traded value (or volume). Watching it over time shows how fee changes and new venues shift trading behaviour.

## What the sample data shows

1. **Fee structures move flow.** When the inverted venue raised its taker rebate, takers sent it more orders and its share rose 7 points.
2. **Fill rate is not execution quality.** The inverted venue filled the most passive orders but kept the least per fill after adverse selection and fees.
3. **Dark books help takers with price improvement** but fill passive orders less often.
4. **Advice to a client is a trade-off.** Higher net capture can mean a lower fill rate; which matters more depends on the client's urgency.
