"""Money is always integer kopecks, including report totals."""
import re
from decimal import Decimal, ROUND_HALF_UP


def minor(value: str) -> int:
    text = value.strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", text):
        raise ValueError("Введите сумму от 0 до 9 999 999 999,99 ₽ с точностью до копейки.")
    return int(Decimal(text) * 100)


def money(amount: int) -> str:
    rub, kop = divmod(abs(amount), 100)
    number = f"{rub:,}".replace(",", " ")
    return ("−" if amount < 0 else "") + number + (f",{kop:02}" if kop else "") + " ₽"


def margin(profit: int, revenue: int) -> Decimal | None:
    if revenue == 0:
        return None
    return (Decimal(profit * 100) / revenue).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def percent(value: int, base: int) -> str:
    result = margin(value, base)
    return "—" if result is None else f"{result}%".replace(".", ",")
