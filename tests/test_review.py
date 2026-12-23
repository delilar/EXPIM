"""Regressions found during the employer-style review. All data is in RAM."""
import pytest

from core.operations import Entry, post
from database.connection import connect
from services.analytics import IncompleteReport, dates, report


@pytest.fixture
def db():
    connection = connect(":memory:")
    try:
        yield connection
    finally:
        connection.close()


def test_product_identity_survives_duplicate_names(db):
    with db:
        db.execute("INSERT INTO products VALUES(3, 'SKU-Other', 'Товар А')")
    post(db, Entry("2026-12-01", 3, 2, 10000))
    post(db, Entry("2026-12-07", 3, 1, 40000, 2))
    r = report(db, *dates(db))
    assert {g["sku"]: g["profit"] for g in r["products"]} == {
        "SKU-A": 85000, "SKU-B": 76000, "SKU-Other": 30000}
    assert {g["product_id"]: g["value"] for g in r["stock"]} == {1: 100000, 2: 180000, 3: 10000}
    assert report(db, *dates(db), product=3)["sales"][0]["sku"] == "SKU-Other"


@pytest.mark.parametrize("damage", [
    "DELETE FROM fifo_allocations WHERE sale_id=4",
    "DELETE FROM fifo_allocations WHERE sale_id=4 AND receipt_id=1",
    "UPDATE fifo_allocations SET unit_cost_minor=0 WHERE sale_id=4",
    "DELETE FROM financial_operations WHERE sale_id=4",
    "DELETE FROM financial_operations WHERE sale_id=4 AND category='logistics'",
])
def test_incomplete_sale_blocks_report(db, damage):
    with db:
        db.execute(damage)
    assert db.execute("PRAGMA foreign_key_check").fetchall() == []
    with pytest.raises(IncompleteReport, match="№4"):
        report(db, *dates(db))


def test_prior_sale_on_other_channel_affects_stock(db):
    with db:
        db.execute("DELETE FROM fifo_allocations WHERE sale_id=4")
    with pytest.raises(IncompleteReport, match="№4"):
        report(db, "2026-12-06", "2026-12-07", market=2)
    assert report(db, "2026-12-04", "2026-12-04")["balance"]["value"] == 680000


def test_overdrawn_lot_blocks_report(db):
    with db:
        db.execute("UPDATE fifo_allocations SET receipt_id=1,unit_cost_minor=80000 WHERE sale_id=5")
    with pytest.raises(IncompleteReport, match="Партия №1"):
        report(db, *dates(db))


def test_orphan_sale_cannot_disappear_in_join(db):
    # Simulate an incomplete import outside the normal foreign-key enforcing service.
    db.execute("PRAGMA foreign_keys=OFF")
    with db:
        db.execute("UPDATE sales SET marketplace_id=999 WHERE id=4")
    db.execute("PRAGMA foreign_keys=ON")
    with pytest.raises(IncompleteReport, match="2 из 3"):
        report(db, *dates(db))


@pytest.mark.parametrize("external_id", [None, "", "   "])
def test_import_must_have_a_stable_id(db, external_id):
    count = db.execute("SELECT COUNT(*) FROM operations").fetchone()[0]
    with pytest.raises(ValueError, match="внешний ID"):
        post(db, Entry("2026-12-02", 1, 1, 90000), source="wb", external_id=external_id)
    assert db.execute("SELECT COUNT(*) FROM operations").fetchone()[0] == count


def test_retry_normalizes_external_id_but_keeps_accounts_separate(db):
    entry = Entry("2026-12-02", 1, 1, 90000)
    first = post(db, entry, source="ozon", external_id=" doc-123 ")
    assert post(db, entry, source="ozon", external_id="doc-123") == first
    assert post(db, entry, source="ozon", account="other", external_id="doc-123") != first
    assert post(db, entry) != post(db, entry)
