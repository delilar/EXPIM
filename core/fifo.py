"""Rebuild one stock pool. Events must be ordered by day, rank, id."""
from collections import deque
from collections.abc import Iterable
from typing import NamedTuple


class Allocation(NamedTuple):
    sale_id: int
    receipt_id: int
    quantity: int
    unit_cost_minor: int


class Shortage(ValueError):
    pass


def allocate(events: Iterable[tuple[str, int, int, int, int]]) -> list[Allocation]:
    lots = deque()
    available = 0
    allocations = []
    for day, rank, op_id, quantity, cost in events:
        if rank == 0:
            lots.append((op_id, quantity, cost))
            available += quantity
            continue
        if quantity > available:
            raise Shortage(
                f"Недостаточно товара на {day} для продажи №{op_id}. "
                f"Нужно {quantity} шт., доступно {available} шт. Изменения отменены."
            )
        available -= quantity
        while quantity:
            lot_id, left, price = lots.popleft()
            used = min(left, quantity)
            allocations.append(Allocation(op_id, lot_id, used, price))
            quantity -= used
            if left > used:
                lots.appendleft((lot_id, left - used, price))
    return allocations
