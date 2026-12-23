from dataclasses import replace
from decimal import Decimal

import pytest

from core.fifo import Shortage
from core.finance import margin, minor, money
from core.operations import Entry, post
from database.connection import connect
from services.analytics import dates, report


@pytest.fixture
def db(tmp_path):
    connection = connect(tmp_path / "test.sqlite3")
    yield connection
    connection.close()


def snapshot(db):
    return report(db, *dates(db))


def test_demo_sql_fifo_and_balances(db):
    result = snapshot(db)
    k = result["kpi"]
    assert k == dict(qty=5, revenue=690000, cost=400000, commission=69000,
                     logistics=27000, advertising=33000, expenses=129000, profit=161000)
    assert margin(k["profit"], k["revenue"]) == Decimal("23.33")
    assert result["balance"] == dict(remaining=4, value=280000)
    assert [(r["product"], r["remaining"], r["value"]) for r in result["stock"]] == [
        ("Товар А", 1, 100000), ("Товар Б", 3, 180000)]
    assert [(s["cost"], s["expenses"], s["profit"]) for s in result["sales"]] == [
        (180000, 55000, 65000), (100000, 30000, 20000), (120000, 44000, 76000)]
    assert [(a["id"], a["qty"], a["price"]) for a in result["allocations"][4]] == [
        (1, 1, 80000), (2, 1, 100000)]
    assert [(s["product"], s["profit"]) for s in result["products"]] == [
        ("Товар А", 85000), ("Товар Б", 76000)]
    assert [(s["market"], s["profit"]) for s in result["markets"]] == [
        ("Ozon", 141000), ("WB", 20000)]
    for sale in result["sales"]:
        parts = result["allocations"][sale["id"]]
        assert sum(p["qty"] for p in parts) == sale["qty"]
        assert all(p["day"] <= sale["day"] for p in parts)
    assert sum(r["total"] for r in result["lots"]) == k["cost"] + result["balance"]["value"]
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_retroactive_receipt_and_retry(db):
    entry = Entry("2026-12-02", 1, 1, 90000)
    op = post(db, entry, external_id="doc-2")
    result = snapshot(db)
    assert result["sales"][0]["cost"] == 170000
    assert result["sales"][2]["cost"] == 120000
    assert result["kpi"]["cost"] == 390000
    assert result["kpi"]["profit"] == 171000
    assert result["balance"] == dict(remaining=5, value=380000)
    assert post(db, entry, external_id="doc-2") == op
    assert snapshot(db) == result
    assert db.execute("SELECT COUNT(*) FROM operation_revisions").fetchone()[0] == 7


def test_period_cutoffs_empty_and_filters(db):
    r = report(db, "2026-12-06", "2026-12-07")
    assert [r["kpi"][key] for key in ("revenue", "cost", "expenses", "profit")] == [
        390000, 220000, 74000, 96000]
    assert r["balance"] == dict(remaining=4, value=280000)
    earlier = report(db, "2026-12-05", "2026-12-05")
    assert earlier["kpi"]["profit"] == 65000
    assert earlier["balance"] == dict(remaining=7, value=500000)
    empty = report(db, "2026-12-08", "2026-12-09")
    assert not empty["sales"] and empty["balance"] == r["balance"]
    assert margin(0, 0) is None
    ozon = report(db, *dates(db), market=1)
    assert ozon["balance"] == r["balance"] and ozon["kpi"]["profit"] == 141000
    assert report(db, *dates(db), product=1)["balance"] == dict(remaining=1, value=100000)


def test_stockout_rolls_back_even_when_later_receipts_exist(db):
    before = list(db.iterdump())
    for day in ("2026-12-08", "2026-12-02"):
        with pytest.raises(Shortage):
            post(db, Entry(day, 1, 2, 150000, 1, 500))
        assert list(db.iterdump()) == before


def test_revision_history_conflict_and_rejected_correction(db):
    source = dict(source="demo", external_id="2")
    entry = Entry("2026-12-03", 1, 3, 110000)
    post(db, entry, expected_revision=1, **source)
    assert snapshot(db)["kpi"]["profit"] == 141000
    before = list(db.iterdump())
    with pytest.raises(ValueError, match="Конфликт"):
        post(db, replace(entry, price=90000), expected_revision=1, **source)
    with pytest.raises(Shortage):
        post(db, replace(entry, qty=1), expected_revision=2, **source)
    assert list(db.iterdump()) == before
    assert db.execute("SELECT COUNT(*) FROM operation_revisions WHERE operation_id=2").fetchone()[0] == 2


def test_same_day_order_and_sale_revision(db):
    sale = Entry("2026-12-05", 1, 1, 155001, 2, 101, 202, 303)
    key = dict(source="fixture", account="1", external_id="x")
    op = post(db, sale, **key)
    # This lot arrived in the system later, but should precede same-day sales.
    lot = post(db, Entry("2026-12-05", 1, 1, 20000))
    post(db, replace(sale, qty=2), **key, expected_revision=1)
    data = snapshot(db)
    assert [r["id"] for r in data["allocations"][op]] == [2]
    assert data["allocations"][5][0]["id"] == lot
    assert data["sales"][1]["profit"] == 109396
    assert data["balance"] == dict(remaining=3, value=180000)


def test_reopen_does_not_duplicate(tmp_path):
    path = tmp_path / "again.db"
    db = connect(path)
    post(db, Entry("2026-12-08", 2, 1, 1, 1))
    db.close()
    db = connect(path)
    try:
        assert len(snapshot(db)["sales"]) == 4
        assert snapshot(db)["sales"][-1]["profit"] == -59999
    finally:
        db.close()


def test_money():
    assert minor("0,01") == 1
    assert minor("1500.55") == 150055
    assert money(-1) == "−0,01 ₽"
    for invalid in ("1.001", "-1", "nan", "1e2", "1 000", ""):
        with pytest.raises(ValueError):
            minor(invalid)
