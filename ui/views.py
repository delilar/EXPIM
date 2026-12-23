from datetime import date
from html import escape

import streamlit as st

from core.finance import money, percent
from core.operations import FEES
from services.models import Product, Report

LABELS = dict(commission="Комиссия", logistics="Логистика", advertising="Реклама")
COLORS = ("#14735e", "#8298d9", "#e7ae54")
MODES = {"profit": "Прибыль", "revenue": "Выручка", "cost": "Себестоимость", "expenses": "Расходы"}


def product_label(row: Product) -> str:
    return f'{escape(row["product"])}<span class="sku">{escape(row["sku"])}</span>'


def day(value):
    return date.fromisoformat(value).strftime("%d.%m.%Y")


def pnl(value):
    css = "minus" if value < 0 else "plus"
    return f'<span class="{css}">{money(value)}</span>'


def market(name):
    css = "oz" if name == "Ozon" else "wb"
    return f'<span class="{css}">{escape(name)}</span>'


def panel(title, body, note=""):
    st.html(f'<div class="panel"><div class="pt">{title}<span class="sub">{note}</span></div>{body}</div>')


def table(title, headers, rows, note=""):
    head = "".join(f"<th>{h}</th>" for h in headers)
    lines = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
    html = (f'<div class="scroll"><table><thead><tr>{head}</tr></thead>'
            f'<tbody>{lines}</tbody></table></div>')
    panel(title, html if lines else '<div class="caption">Нет операций за этот период</div>', note)


def performance(rows, dimension):
    is_product = dimension == "product"
    data = []
    for r in rows:
        first = product_label(r) if is_product else market(r[dimension])
        css = "red" if r["profit"] < 0 else ""
        rate = percent(r["profit"], r["revenue"])
        data.append([first, r["qty"], money(r["revenue"]), money(r["cost"]), money(r["expenses"]),
                     percent(r["expenses"], r["revenue"]), pnl(r["profit"]), f'<span class="pill {css}">{rate}</span>'])
    table("По товарам" if is_product else "По площадкам",
          ["Товар" if is_product else "Канал", "Шт.", "Выручка", "FIFO", "Расходы", "Расходы, %", "Прибыль", "Маржа"], data)


def expenses(k):
    total = k["expenses"]
    legend, stops, prev = "", [], 0
    for name, color in zip(FEES, COLORS):
        legend += (f'<div><span><i style="background:{color}"></i>{LABELS[name]}</span>'
                   f'<b>{money(k[name])}</b></div>')
        # Only the visual angle is rounded. Financial values remain in kopecks.
        end = prev + k[name]
        if total:
            stops.append(f"{color} {prev*36000//total/100}deg {end*36000//total/100}deg")
        prev = end
    fill = "conic-gradient(" + ",".join(stops) + ")" if total else "#edf1f0"
    body = (f'<div class="breakdown"><div class="donut" style="background:{fill}">'
            f'<div>{percent(total,k["revenue"])}</div></div><div class="legend">{legend}</div></div>')
    panel("Структура расходов", body, "Доля в выручке")


def stock(r, end):
    rows = [[product_label(x), x["remaining"], money(x["value"])] for x in r["stock"]]
    table("Остатки", ["Товар", "Шт.", "По закупке"], rows, f"Общий склад · {day(end)}")


def navigate(metric):
    st.session_state["section"] = "Остатки" if metric == "value" else "Продажи"
    if metric in MODES:
        st.session_state["detail_mode"] = MODES[metric]


def overview(r: Report, end: str) -> None:
    k, b = r["kpi"], r["balance"]
    cards = [
        ("profit", "Убыток" if k["profit"] < 0 else "Прибыль", k["profit"], f'Маржа {percent(k["profit"], k["revenue"])}'),
        ("revenue", "Выручка", k["revenue"], f'Продано {k["qty"]} шт.'),
        ("cost", "Себестоимость", k["cost"], "По методу FIFO"),
        ("expenses", "Расходы", k["expenses"], f'{percent(k["expenses"], k["revenue"])} от выручки' if k["revenue"] else "По продажам"),
        ("value", "В остатках", b["value"], f'{b["remaining"]} шт. · общий склад'),
    ]
    for column, (key, title, number, note) in zip(st.columns(5), cards):
        with column, st.container(key="card_" + key):
            tone = "loss" if number < 0 else "neutral" if number == 0 else "positive"
            st.html(f'<div class="{tone}"><div class="klabel">{title}<span>↗</span></div>'
                    f'<div class="amount">{money(number)}</div><div class="under">{note}</div></div>')
            st.button(f"Открыть расчёт «{title}»", key="go_" + key, on_click=navigate, args=(key,))
    if not r["sales"]:
        st.info("За выбранный период продаж нет. Остатки рассчитаны на конец периода.")
    left, right = st.columns([1.66, 1])
    with left:
        performance(r["products"], "product")
        performance(r["markets"], "market")
    with right:
        expenses(k)
        stock(r, end)
    st.html('<div class="footer">Выберите карточку, чтобы перейти к операциям. '
            'Прибыль указана до налогов и общехозяйственных расходов.</div>')


def lots(r: Report, start: str, end: str, inventory: bool) -> None:
    if inventory:
        stock(r, end)
        rows = [x for x in r["lots"] if x["remaining"]]
        title = "Неизрасходованные партии"
    else:
        rows = [x for x in r["lots"] if x["day"] >= start]
        title = "Поступления за период"
    table(title, ["Партия", "Дата", "Товар", "Принято, шт.", "Цена", "Закупка", "Остаток, шт.", "Стоимость остатка"],
          [[f'№{x["id"]}', day(x["day"]), product_label(x), x["qty"], money(x["price"]),
            money(x["total"]), x["remaining"], money(x["value"])] for x in rows],
          "На " + day(end))


def sale_summary(r: Report, mode: str) -> None:
    headers = ["Продажа", "Дата", "Канал", "Товар"]
    lines = []
    key = next(k for k, label in MODES.items() if label == mode)
    extra = {
        "revenue": ["Шт.", "Цена за шт.", "Выручка"],
        "expenses": [*LABELS.values(), "Расходы", "Расходы, %"],
        "cost": ["Партия", "Поступление", "Списано, шт.", "Цена закупки", "FIFO"],
        "profit": ["Шт.", "Цена", "Выручка", "FIFO", "Расходы", "Прибыль"],
    }
    for row in r["sales"]:
        base = [f'№{row["id"]}', day(row["day"]), market(row["market"]), product_label(row)]
        if key == "cost":
            for part in r["allocations"][row["id"]]:
                lines.append(base + [f'№{part["id"]}', day(part["day"]), part["qty"],
                                     money(part["price"]), money(part["cost"])])
        elif key == "expenses":
            lines.append(base + [money(row[name]) for name in FEES]
                         + [money(row["expenses"]), percent(row["expenses"], row["revenue"])])
        else:
            line = base + [row["qty"], money(row["price"]), money(row["revenue"])]
            if key == "profit":
                line.extend([money(row["cost"]), money(row["expenses"]), pnl(row["profit"])])
            lines.append(line)
    titles = {"profit": "Продажи", "cost": "Списание партий", "expenses": "Расходы по продажам",
              "revenue": "Выручка по продажам"}
    table(titles[key] + " за период", headers + extra[key], lines, mode + " · " + money(r["kpi"][key]))


def sales(r: Report) -> None:
    items = r["sales"]
    if not items:
        st.info("Нет продаж по этим фильтрам. Попробуйте изменить период или площадку.")
        return
    if not st.session_state.get("detail_mode"):
        st.session_state.detail_mode = MODES["profit"]
    mode = st.segmented_control("Показатель", list(MODES.values()), key="detail_mode",
                                label_visibility="collapsed") or MODES["profit"]
    sale_summary(r, mode)
    labels = {x["id"]: f'№{x["id"]}  ·  {day(x["day"])}  ·  {x["market"]}  ·  {x["product"]} ({x["sku"]})  ·  {x["qty"]} шт.' for x in items}
    selected = st.selectbox("Разобрать продажу", list(labels), format_func=labels.get)
    sale = next(x for x in items if x["id"] == selected)
    left, right = st.columns([1.3, 1])
    with left:
        table("Списанные партии", ["Партия", "Поступление", "Шт.", "Цена", "Сумма"],
              [[f'№{x["id"]}', day(x["day"]), x["qty"], money(x["price"]), money(x["cost"])]
               for x in r["allocations"][selected]], "FIFO · " + money(sale["cost"]))
        expenses(sale)
    with right:
        rows = [("Выручка", money(sale["revenue"])), ("Себестоимость", money(-sale["cost"]))]
        rows.extend((LABELS[name], money(-sale[name])) for name in FEES)
        rows.append(("Прибыль", pnl(sale["profit"])))
        panel("Расчёт прибыли", "".join(f'<div class="pair">{key}<b>{value}</b></div>' for key, value in rows),
              "Маржа " + percent(sale["profit"], sale["revenue"]))
