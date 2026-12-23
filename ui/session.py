"""The optional sandbox is a SQLite snapshot scoped to one Streamlit session."""
from contextlib import contextmanager, closing

import streamlit as st

from database.connection import connect


@contextmanager
def session_db(*, write=False):
    demo = st.session_state.get("demo_snapshot")
    with closing(connect(":memory:" if demo is not None else None)) as db:
        if demo is not None:
            db.deserialize(demo)
        yield db
        if write and demo is not None:
            st.session_state.demo_snapshot = db.serialize()


@st.dialog("Демонстрационные данные")
def start_demo():
    st.write("Открыть исходные 3 поступления и 3 продажи в отдельной копии?")
    st.caption("Текущая база останется без изменений. Демо доступно только до выхода из него или перезагрузки вкладки.")
    if st.button("Открыть копию", type="primary"):
        with closing(connect(":memory:")) as db:
            st.session_state.demo_snapshot = db.serialize()
        st.session_state.notice = "Открыта отдельная копия исходных данных."
        st.rerun()


def leave_demo():
    st.session_state.pop("demo_snapshot", None)
    st.session_state.notice = "Вы вернулись к сохранённой базе."
