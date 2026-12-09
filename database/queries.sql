-- A. PENDING transfers created more than one hour ago.
SELECT t.id AS transfer_id, c.name AS customer, r.name AS recipient,
       t.amount_cents / 100.0 AS amount_usd, t.created_at
FROM transfers AS t
JOIN customers AS c ON c.id = t.customer_id
JOIN recipients AS r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < datetime('now', '-1 hour')
ORDER BY t.created_at, t.id;

-- B. Total recorded amounts and fees per customer in the current UTC month.
-- Put the date filters in the JOIN so customers with zero activity still appear.
-- Sum whole cents first, then convert the report totals to USD.
SELECT c.id AS customer_id, c.name AS customer,
       COALESCE(SUM(t.amount_cents), 0) / 100.0 AS amount_usd,
       COALESCE(SUM(t.fee_cents), 0) / 100.0 AS fees_usd
FROM customers AS c
LEFT JOIN transfers AS t ON t.customer_id = c.id
    AND t.created_at >= datetime('now', 'start of month')
    AND t.created_at < datetime('now', 'start of month', '+1 month')
GROUP BY c.id, c.name
ORDER BY amount_usd DESC, c.id;

-- C. Customers with no transfer records in any status.
SELECT c.id AS customer_id, c.name AS customer
FROM customers AS c
WHERE NOT EXISTS (SELECT 1 FROM transfers AS t WHERE t.customer_id = c.id)
ORDER BY c.id;
