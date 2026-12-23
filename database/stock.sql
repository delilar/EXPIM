-- Closing lots include earlier receipts and exclude consumption after the cutoff.
WITH consumed AS (
    SELECT a.receipt_id, SUM(a.quantity) AS used
    FROM fifo_allocations a JOIN sales s ON s.id=a.sale_id
    WHERE s.occurred_at <= :end GROUP BY a.receipt_id
)
SELECT r.id, r.occurred_at AS day, r.product_id, p.sku, p.name AS product, r.quantity AS qty,
       r.unit_cost_minor AS price, r.quantity*r.unit_cost_minor AS total,
       r.quantity-COALESCE(c.used,0) AS remaining,
       (r.quantity-COALESCE(c.used,0))*r.unit_cost_minor AS value
FROM receipts r JOIN products p ON p.id=r.product_id
LEFT JOIN consumed c ON c.receipt_id=r.id
WHERE r.occurred_at <= :end AND (:product IS NULL OR r.product_id=:product)
ORDER BY r.occurred_at,r.id;
