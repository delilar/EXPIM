-- One row per sale. Aggregate the two one-to-many joins independently.
WITH selected AS (
    SELECT s.*, p.sku, p.name AS product, m.code AS market
    FROM sales s JOIN products p ON s.product_id=p.id
    JOIN marketplaces m ON s.marketplace_id=m.id
    WHERE s.occurred_at BETWEEN :start AND :end
      AND (:product IS NULL OR s.product_id=:product)
      AND (:market IS NULL OR s.marketplace_id=:market)
), costs AS (
    SELECT a.sale_id, SUM(a.quantity*a.unit_cost_minor) AS cost
    FROM fifo_allocations a JOIN selected s ON s.id=a.sale_id GROUP BY a.sale_id
), fees AS (
    SELECT f.sale_id, COUNT(*) AS fee_count,
           SUM(CASE WHEN category='commission' THEN amount_minor ELSE 0 END) AS commission,
           SUM(CASE WHEN category='logistics' THEN amount_minor ELSE 0 END) AS logistics,
           SUM(CASE WHEN category='advertising' THEN amount_minor ELSE 0 END) AS advertising,
           SUM(amount_minor) AS expenses
    FROM financial_operations f JOIN selected s ON s.id=f.sale_id GROUP BY f.sale_id
), facts AS (
    SELECT s.id, s.occurred_at AS day, s.product_id, s.sku, s.product, s.market, s.quantity AS qty,
           s.unit_price_minor AS price, s.quantity*s.unit_price_minor AS revenue,
           c.cost, f.commission, f.logistics, f.advertising, f.expenses, f.fee_count
    FROM selected s LEFT JOIN costs c ON c.sale_id=s.id LEFT JOIN fees f ON f.sale_id=s.id
)
SELECT *, revenue-cost-expenses AS profit FROM facts ORDER BY day,id;
