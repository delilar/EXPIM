import sqlite3
from pathlib import Path
from typing import cast

from core.operations import FEES
from services.models import Balance, Lot, Metrics, Part, Report, Sale

SQL = Path(__file__).resolve().parents[1] / "database"
REPORT = (SQL / "reports.sql").read_text("utf-8")
STOCK = (SQL / "stock.sql").read_text("utf-8")
CHECK_STOCK = (SQL / "check_stock.sql").read_text("utf-8")
METRICS = ("qty", "revenue", "cost", *FEES, "expenses", "profit")


class IncompleteReport(ValueError):
    """No KPI should be rendered from an incomplete snapshot."""


def totals(rows, fields=METRICS):
    return {key: sum(row[key] for row in rows) for key in fields}


def grouped(rows, by, fields=METRICS):
    groups = {}
    for row in rows:
        groups.setdefault(row[by], []).append(row)
    result = []
    for key, items in sorted(groups.items()):
        group = {by: key, **totals(items, fields)}
        if by == "product_id":
            group.update(product=items[0]["product"], sku=items[0]["sku"])
        result.append(group)
    return result


def checked_sales(db: sqlite3.Connection, params: dict) -> list[Sale]:
    invalid = db.execute(CHECK_STOCK, params).fetchone()
    if invalid:
        raise IncompleteReport(f"Продажа №{invalid[0]} — проверьте количество, цену и партии FIFO.")
    expected = db.execute("""
        SELECT COUNT(*) FROM sales WHERE occurred_at BETWEEN :start AND :end
          AND (:product IS NULL OR product_id=:product)
          AND (:market IS NULL OR marketplace_id=:market)
    """, params).fetchone()[0]
    sales = []
    for row in db.execute(REPORT, params):
        record = dict(row)
        if record.pop("fee_count") != len(FEES):
            raise IncompleteReport(f"Продажа №{row['id']} — нет полного набора расходов.")
        sales.append(cast(Sale, record))
    if len(sales) != expected:
        raise IncompleteReport(f"В отчёт попало {len(sales)} из {expected} продаж. Проверьте справочники.")
    return sales


def report(db: sqlite3.Connection, start: str, end: str, product: int | None = None,
           market: int | None = None) -> Report:
    if start > end:
        raise ValueError("Начало периода позже его окончания.")
    params = dict(start=start, end=end, product=product, market=market)
    with db:
        db.execute("BEGIN")
        sales = checked_sales(db, params)
        lots = [cast(Lot, dict(r)) for r in db.execute(STOCK, params)]
        for lot in lots:
            if lot["remaining"] < 0:
                raise IncompleteReport(f"Партия №{lot['id']} — списано больше доступного.")
        allocations: dict[int, list[Part]] = {}
        for row in db.execute("""
            SELECT a.sale_id, r.id, r.occurred_at AS day, a.quantity AS qty,
                   a.unit_cost_minor AS price, a.quantity*a.unit_cost_minor AS cost
            FROM fifo_allocations a JOIN receipts r ON r.id=a.receipt_id
            JOIN sales s ON s.id=a.sale_id
            WHERE s.occurred_at BETWEEN :start AND :end
              AND (:product IS NULL OR s.product_id=:product)
              AND (:market IS NULL OR s.marketplace_id=:market)
            ORDER BY r.occurred_at,r.id
        """, params):
            allocations.setdefault(row["sale_id"], []).append(cast(Part, dict(row)))
    return Report(sales=sales, lots=lots, allocations=allocations, kpi=cast(Metrics, totals(sales)),
                  products=grouped(sales, "product_id"), markets=grouped(sales, "market"),
                  stock=grouped(lots, "product_id", ("remaining", "value")),
                  balance=cast(Balance, totals(lots, ("remaining", "value"))))


def dates(db: sqlite3.Connection) -> tuple[str, str]:
    row = db.execute("""
        SELECT MIN(occurred_at), MAX(occurred_at) FROM
        (SELECT occurred_at FROM receipts UNION ALL SELECT occurred_at FROM sales)
    """).fetchone()
    if not row[0]:
        raise IncompleteReport("В журнале отсутствуют операции.")
    return row[0], row[1]
