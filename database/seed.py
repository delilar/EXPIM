from core.operations import Entry, _record


def seed(db):
    db.execute("INSERT INTO warehouses VALUES (1,'Общий склад')")
    db.executemany("INSERT INTO products VALUES(?,?,?)",
                   [(1, "SKU-A", "Товар А"), (2, "SKU-B", "Товар Б")])
    db.executemany("INSERT INTO marketplaces VALUES(?,?)", [(1, "Ozon"), (2, "WB")])
    # The source provides no external SKUs, so the mapping table stays empty.
    entries = [
        Entry("2026-12-01", 1, 1, 80000),
        Entry("2026-12-03", 1, 3, 100000),
        Entry("2026-12-04", 2, 5, 60000),
        Entry("2026-12-05", 1, 2, 150000, 1, 30000, 10000, 15000),
        Entry("2026-12-06", 1, 1, 150000, 2, 15000, 5000, 10000),
        Entry("2026-12-07", 2, 2, 120000, 1, 24000, 12000, 8000),
    ]
    for number, entry in enumerate(entries, start=1):
        _record(db, entry, "demo", "local", str(number), None)
