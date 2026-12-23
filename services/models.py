"""Read contracts. All amounts are integer kopecks, including negative profit."""
from typing import TypedDict


class Metrics(TypedDict):
    qty: int
    revenue: int
    cost: int
    commission: int
    logistics: int
    advertising: int
    expenses: int
    profit: int


class Product(TypedDict):
    product_id: int
    sku: str
    product: str


class Sale(Metrics, Product):
    id: int
    day: str
    price: int
    market: str


class Lot(Product):
    id: int
    day: str
    qty: int
    price: int
    total: int
    remaining: int
    value: int


class Part(TypedDict):
    sale_id: int
    id: int
    day: str
    qty: int
    price: int
    cost: int


class Balance(TypedDict):
    remaining: int
    value: int


class ProductMetrics(Metrics, Product):
    pass


class MarketMetrics(Metrics):
    market: str


class ProductBalance(Balance, Product):
    pass


class Report(TypedDict):
    sales: list[Sale]
    lots: list[Lot]
    allocations: dict[int, list[Part]]
    kpi: Metrics
    products: list[ProductMetrics]
    markets: list[MarketMetrics]
    stock: list[ProductBalance]
    balance: Balance
