-- Daily share of traded value by venue, with venue attributes (JOIN trades -> venues).
WITH daily AS (
  SELECT t.date, v.venue, v.book, v.fee_model, SUM(t.price * t.quantity) AS value
  FROM trades t
  JOIN venues v ON v.venue_id = t.venue_id
  GROUP BY t.date, v.venue, v.book, v.fee_model
)
SELECT date, venue, book, fee_model, value,
       ROUND(value / SUM(value) OVER (PARTITION BY date), 4) AS share_of_value
FROM daily
ORDER BY date, venue;
