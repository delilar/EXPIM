from datetime import date
from pathlib import Path
import sqlite3
from uuid import uuid4

import streamlit as st

from services.analytics import IncompleteReport, dates, report
from ui.forms import new_operation
from ui.session import leave_demo, session_db, start_demo
from ui.views import lots, overview, sales


PAGES = {"Обзор": "Финансовый обзор", "Продажи": "Продажи", "Поступления": "Поступления", "Остатки": "Остатки"}
st.set_page_config(page_title="EXPIM · Аналитика", page_icon="📊", layout="wide")
st.html(Path(__file__).parent / "ui" / "style.css")


def clear_filters():
    st.session_state.period = st.session_state.bounds
    st.session_state.sku = 0
    st.session_state.channel = 0


def main(db):
    products = dict(db.execute("SELECT id,name || ' · ' || sku FROM products ORDER BY id"))
    markets = dict(db.execute("SELECT id,code FROM marketplaces ORDER BY id"))
    first, last = dates(db)
    st.session_state.bounds = (date.fromisoformat(first), date.fromisoformat(last))
    if "period" not in st.session_state:
        clear_filters()
    if not st.session_state.get("section"):
        st.session_state.section = "Обзор"
    notice = st.session_state.pop("notice", None)
    if notice:
        clear_filters()
        st.session_state.section = "Обзор"
    brand, nav, demo, add = st.columns([1, 3.4, .75, .9], vertical_alignment="center")
    brand.html('<div class="brand"><i><b></b><b></b><b></b></i>EXPIM</div>')
    page = nav.segmented_control("Раздел", list(PAGES), key="section",
                                 label_visibility="collapsed", width="stretch") or "Обзор"
    if "demo_snapshot" in st.session_state:
        demo.button("Выйти", help="Вернуться к сохранённой базе", width="stretch", on_click=leave_demo)
        st.info("Демокопия в памяти. При выходе или перезагрузке вкладки изменения в копии исчезнут.")
    elif demo.button("Демо", help="Открыть исходный пример в отдельной копии", width="stretch"):
        start_demo()
    add_clicked = add.button("Добавить", icon=":material/add:", type="primary", width="stretch")
    st.html('<div class="topline"></div>')
    head, period, sku, channel, reset = st.columns([2.15, 1.5, 1.1, 1.1, .34], vertical_alignment="bottom")
    head.html(f'<div class="pagetitle">{PAGES[page]}</div>')
    selected = period.date_input("Период",
                                 min_value=date(2000, 1, 1), max_value=date(2100, 12, 31),
                                 format="DD.MM.YYYY", key="period")
    product = sku.selectbox("Товар", [0, *products], format_func={0: "Все товары", **products}.get, key="sku")
    warehouse = page in ("Поступления", "Остатки")
    market = channel.selectbox("Площадка", [0, *markets], format_func={0: "Все площадки", **markets}.get,
                               key="channel", disabled=warehouse)
    reset.button("", icon=":material/restart_alt:", help="Сбросить фильтры",
                 key="reset", on_click=clear_filters, width="stretch")
    if notice:
        st.success(notice)
    if not isinstance(selected, (list, tuple)) or len(selected) != 2:
        st.info("Выберите обе границы периода.")
        return
    start, end = [v.isoformat() for v in selected]
    if add_clicked:
        new_operation(products, markets, end, str(uuid4()), product, market)
    if warehouse and market:
        st.caption("Общий склад. Выбор площадки действует только на показатели продаж.")
    with st.spinner("Считаем показатели…"):
        result = report(db, start, end, product or None, market or None)
    if page == "Обзор":
        overview(result, end)
    elif page == "Продажи":
        sales(result)
    else:
        lots(result, start, end, page == "Остатки")


try:
    with session_db() as connection:
        main(connection)
except IncompleteReport as error:
    st.error(f"Расчёт остановлен. {error} Показатели скрыты до сверки данных.")
except (sqlite3.Error, OSError, ValueError) as error:
    st.error(f"Не удалось открыть отчёт. Проверьте фильтры и доступ к базе. {error}")
