-- The common warehouse includes earlier sales and sales on other channels.
-- The first invalid sale blocks the report instead of producing an estimated cost.
SELECT s.id
FROM sales s
LEFT JOIN fifo_allocations a ON a.sale_id=s.id
LEFT JOIN receipts r ON r.id=a.receipt_id
WHERE s.occurred_at <= :end AND (:product IS NULL OR s.product_id=:product)
GROUP BY s.id
HAVING COALESCE(SUM(a.quantity), 0) <> s.quantity
    OR MAX(CASE WHEN r.id IS NULL OR r.product_id <> s.product_id
                    OR r.warehouse_id <> s.warehouse_id OR r.occurred_at > s.occurred_at
                    OR r.unit_cost_minor <> a.unit_cost_minor THEN 1 ELSE 0 END) = 1
LIMIT 1;
