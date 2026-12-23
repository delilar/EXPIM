from datetime import date
import sqlite3

import streamlit as st

from core.finance import minor
from core.operations import Entry, post
from ui.session import session_db


@st.dialog("Новая операция", width="large")
def new_operation(products, markets, end, request_id, product_id, market_id):
    kind = st.segmented_control("Тип", ["Поступление", "Продажа"], default="Поступление",
                                selection_mode="single", label_visibility="collapsed")
    if not kind:
        st.info("Выберите тип операции.")
        return
    sale = kind == "Продажа"
    with st.form("create_" + request_id + kind):
        left, right = st.columns(2)
        when = left.date_input("Дата операции", value=date.fromisoformat(end),
                               min_value=date(2000, 1, 1), max_value=date(2100, 12, 31), format="DD.MM.YYYY")
        product = right.selectbox("Товар", list(products), format_func=products.get,
                                  index=list(products).index(product_id) if product_id else 0)
        if sale:
            market = st.selectbox("Площадка", list(markets), format_func=markets.get,
                                  index=list(markets).index(market_id) if market_id else 0)
        left, right = st.columns(2)
        qty = left.number_input("Количество, шт.", min_value=1, max_value=1_000_000, step=1)
        price = right.text_input("Цена продажи за шт., ₽" if sale else "Цена закупки за шт., ₽",
                                 placeholder="Например, 900,50")
        fees = []
        if sale:
            st.caption("Укажите расходы за всю продажу, в рублях")
            for column, label in zip(st.columns(3), ["Комиссия", "Логистика", "Реклама"]):
                fees.append(column.text_input(label, value="0"))
        submitted = st.form_submit_button("Сохранить и пересчитать", type="primary", width="stretch")
    if submitted:
        try:
            if not when:
                raise ValueError("Укажите дату операции.")
            entry = Entry(when.isoformat(), product, qty, minor(price), market if sale else None,
                          *(minor(f) for f in fees))
            with session_db(write=True) as db:
                number = post(db, entry, external_id=request_id)
        except ValueError as exc:
            st.error(str(exc))
        except sqlite3.Error:
            st.error("Не удалось сохранить операцию. Проверьте доступ к базе и повторите попытку.")
        else:
            st.session_state["notice"] = f"{kind} №{number} · {when:%d.%m.%Y}. Показатели пересчитаны за весь период."
            st.rerun()
