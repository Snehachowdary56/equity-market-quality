-- Value-weighted effective spread (bps) by venue and liquidity tier (JOIN trades -> symbols -> venues).
SELECT v.venue, s.liquidity_tier,
       COUNT(*)                                                         AS trades,
       ROUND(SUM(2.0 * ABS(t.price - t.mid) / t.mid * 10000 * t.price * t.quantity)
             / SUM(t.price * t.quantity), 3)                            AS effective_spread_bps
FROM trades t
JOIN symbols s ON s.symbol = t.symbol
JOIN venues  v ON v.venue_id = t.venue_id
GROUP BY v.venue, s.liquidity_tier
ORDER BY v.venue, s.liquidity_tier;
