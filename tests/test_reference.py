"""Independent, per-unit model to check the batch engine over changing histories."""
from datetime import date, timedelta
from random import Random

from core.operations import Entry, post
from database.connection import connect
from services.analytics import report


def test_generated_histories(tmp_path):
    db = connect(tmp_path / "model.sqlite3")
    try:
        db.execute("INSERT INTO products VALUES(3,'TEST','Контроль')")
        db.commit()
        rng = Random(1977)
        # Reference items are individual costs, oldest first.
        units = []
        days = []
        for offset in range(24):
            day = (date(2027, 1, 1) + timedelta(days=offset)).isoformat()
            for _ in range(rng.randrange(1, 4)):
                qty, cost = rng.randint(1, 5), rng.randint(1, 150001)
                post(db, Entry(day, 3, qty, cost))
                units.extend([cost] * qty)
            profit = 0
            for _ in range(rng.randint(0, 3)):
                if not units:
                    break
                qty = rng.randint(1, len(units))
                price = rng.randint(0, 200000)
                fees = [rng.randint(0, 10000) for _ in range(3)]
                post(db, Entry(day, 3, qty, price, rng.randint(1, 2), *fees))
                profit += qty * price - sum(units[:qty]) - sum(fees)
                units = units[qty:]
            days.append((day, profit, len(units), sum(units)))
        # Retrospective reads after all later sales have already consumed lots.
        for day, expected, qty, value in days:
            data = report(db, day, day, product=3)
            assert data["kpi"]["profit"] == expected
            assert data["balance"] == dict(remaining=qty, value=value)
    finally:
        db.close()
