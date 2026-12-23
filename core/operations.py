"""Transactional commands for both manual entry and normalized source records."""
import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import date
from uuid import uuid4

from core.fifo import allocate

FEES = ("commission", "logistics", "advertising")


@dataclass(frozen=True)
class Entry:
    day: str
    product: int
    qty: int
    price: int
    market: int | None = None  # None means a receipt
    commission: int = 0
    logistics: int = 0
    advertising: int = 0
    warehouse: int = 1

    def validate(self):
        if date.fromisoformat(self.day).isoformat() != self.day:
            raise ValueError("Укажите дату в формате ГГГГ-ММ-ДД.")
        if type(self.qty) is not int or not 1 <= self.qty <= 1_000_000:
            raise ValueError("Количество должно быть целым числом от 1 до 1 000 000.")
        fees = [getattr(self, name) for name in FEES]
        if any(type(n) is not int or not 0 <= n < 10**12 for n in [self.price, *fees]):
            raise ValueError("Цена и расходы должны быть целыми неотрицательными суммами в копейках.")
        if self.market is None and any(fees):
            raise ValueError("Расходы площадки можно указать только для продажи.")


def rebuild(db: sqlite3.Connection, product: int, warehouse: int) -> None:
    events = db.execute("""
        SELECT occurred_at, 0 AS rank, id, quantity, unit_cost_minor
        FROM receipts WHERE product_id=? AND warehouse_id=?
        UNION ALL
        SELECT occurred_at, 1, id, quantity, 0
        FROM sales WHERE product_id=? AND warehouse_id=?
        ORDER BY 1,2,3
    """, (product, warehouse) * 2)
    rows = allocate(events)
    db.execute("""DELETE FROM fifo_allocations WHERE sale_id IN
                  (SELECT id FROM sales WHERE product_id=? AND warehouse_id=?)""",
               (product, warehouse))
    db.executemany("INSERT INTO fifo_allocations VALUES(?,?,?,?)", rows)


def post(db: sqlite3.Connection, entry: Entry, *, source: str = "manual",
         account: str = "local", external_id: str | None = None,
         expected_revision: int | None = None) -> int:
    """Same key + same content is a retry. Changes require the last seen revision."""
    source, account = source.strip(), account.strip()
    if not source or not account:
        raise ValueError("Укажите источник и кабинет операции.")
    if external_id is not None and not isinstance(external_id, str):
        raise ValueError("Внешний ID должен быть строкой.")
    key = (external_id or "").strip()
    if not key:
        if source != "manual" or expected_revision is not None:
            raise ValueError("Для импорта и исправлений нужен стабильный внешний ID.")
        key = str(uuid4())
    with db:
        db.execute("BEGIN IMMEDIATE")
        return _record(db, entry, source, account, key, expected_revision)


def _record(db, entry, source, account, external_id, expected_revision):
    entry.validate()
    sale = entry.market is not None
    kind = "sale" if sale else "receipt"
    key = (source, account, kind, external_id)
    payload = json.dumps(asdict(entry), sort_keys=True)
    old = db.execute("""
        SELECT o.id, r.revision, r.payload FROM operations o
        JOIN operation_revisions r ON r.operation_id=o.id
        WHERE o.source=? AND o.account=? AND o.kind=? AND o.external_id=?
        ORDER BY r.revision DESC LIMIT 1
    """, key).fetchone()
    pools = {(entry.product, entry.warehouse)}
    if old:
        op_id, rev, previous = old
        if previous == payload:
            return op_id
        if expected_revision != rev:
            raise ValueError("Конфликт версий операции. Обновите данные.")
        before = json.loads(previous)
        pools.add((before["product"], before["warehouse"]))
    else:
        if expected_revision is not None:
            raise ValueError("Исходная операция не найдена.")
        rev = 0
        op_id = db.execute("""
            INSERT INTO operations(source,account,kind,external_id) VALUES(?,?,?,?)
        """, key).lastrowid

    db.execute("INSERT INTO operation_revisions(operation_id,revision,payload) VALUES(?,?,?)",
               (op_id, rev + 1, payload))
    values = (op_id, entry.day, entry.product, entry.warehouse)
    if sale:
        db.execute("""
            INSERT INTO sales VALUES(?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET occurred_at=excluded.occurred_at,
              product_id=excluded.product_id, warehouse_id=excluded.warehouse_id,
              marketplace_id=excluded.marketplace_id, quantity=excluded.quantity,
              unit_price_minor=excluded.unit_price_minor
        """, (*values, entry.market, entry.qty, entry.price))
        db.executemany("""
            INSERT INTO financial_operations VALUES(?,?,?)
            ON CONFLICT(sale_id,category) DO UPDATE SET amount_minor=excluded.amount_minor
        """, [(op_id, fee, getattr(entry, fee)) for fee in FEES])
    else:
        db.execute("""
            INSERT INTO receipts VALUES(?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET occurred_at=excluded.occurred_at,
              product_id=excluded.product_id, warehouse_id=excluded.warehouse_id,
              quantity=excluded.quantity, unit_cost_minor=excluded.unit_cost_minor
        """, (*values, entry.qty, entry.price))
    for pool in sorted(pools):
        rebuild(db, *pool)
    return op_id
