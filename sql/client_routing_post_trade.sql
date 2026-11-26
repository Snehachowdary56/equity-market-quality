-- Post-trade assessment per client and venue: fill rate, realized spread and net capture of passive fills
-- (JOIN child_orders -> clients -> venues).
SELECT c.client_id, c.client_type, v.venue, v.fee_model,
       COUNT(*)                                                      AS child_orders,
       ROUND(AVG(o.filled), 4)                                       AS fill_rate,
       ROUND(AVG(CASE WHEN o.filled THEN
             (CASE WHEN o.side = 'buy' THEN 1 ELSE -1 END) * (o.mid_after_5min - o.limit_price) / o.limit_price * 10000
             - v.maker_fee / o.limit_price * 10000 END), 3)          AS net_capture_bps
FROM child_orders o
JOIN clients c ON c.client_id = o.client_id
JOIN venues  v ON v.venue_id  = o.venue_id
GROUP BY c.client_id, c.client_type, v.venue, v.fee_model
ORDER BY c.client_id, v.venue;
