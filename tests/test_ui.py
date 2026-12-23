"""Streamlit regression checks. Never connect to a user's database."""
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core.operations import Entry, post
from database.connection import connect


@pytest.fixture
def app(tmp_path, monkeypatch):
    path = tmp_path / "test-ui.sqlite3"
    monkeypatch.setenv("EXPIM_DB", str(path))
    at = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=10)
    return at, path


def html(at):
    assert not at.exception
    return " ".join(x.proto.body for x in at.get("html") if not x.proto.body.startswith("<style>")).replace("\xa0", " ")


def test_period_drilldown_and_reset(app):
    at, _ = app
    assert "Маржа 23,33%" in html(at.run())
    at.date_input(key="period").set_value((date(2026, 12, 6), date(2026, 12, 7))).run()
    assert "960 ₽" in html(at) and "2 800 ₽" in html(at)
    at.button(key="go_cost").click().run()
    assert "Списание партий за период" in html(at)
    assert "2 200 ₽" in html(at)
    at.button(key="reset").click().run()
    assert "4 000 ₽" in html(at)


def test_form_uses_active_filters(app):
    at, _ = app
    at.run().selectbox(key="sku").set_value(2).run()
    at.date_input(key="period").set_value((date(2026, 12, 4), date(2026, 12, 5))).run()
    next(b for b in at.button if b.label == "Добавить").click().run()
    assert not at.exception
    assert at.selectbox[-1].value == 2
    assert at.date_input[-1].value == date(2026, 12, 5)


def test_zero_revenue_loss_and_neutral(app):
    at, path = app
    db = connect(path)
    try:
        post(db, Entry("2026-12-08", 1, 1, 0, 1))
    finally:
        db.close()
    at.run()
    at.date_input(key="period").set_value((date(2026, 12, 8),) * 2).run()
    body = html(at)
    assert 'class="loss"' in body and "Убыток" in body and "−1 000 ₽" in body
    assert "Маржа —" in body
    at.date_input(key="period").set_value((date(2026, 12, 9),) * 2).run()
    assert 'class="neutral"' in html(at) and "Убыток" not in html(at)


def test_incomplete_report_is_not_displayed(app):
    at, path = app
    db = connect(path)
    with db:
        db.execute("DELETE FROM fifo_allocations WHERE sale_id=4 AND receipt_id=1")
    db.close()
    at.run()
    assert "Расчёт остановлен" in at.error[0].value
    assert 'class="amount"' not in html(at)
