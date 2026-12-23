CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS marketplaces (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS marketplace_products (
    marketplace_id INTEGER NOT NULL REFERENCES marketplaces,
    account TEXT NOT NULL,
    external_sku TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products,
    PRIMARY KEY (marketplace_id, account, external_sku)
);
CREATE TABLE IF NOT EXISTS warehouses (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
-- Stable identity survives corrections, including changes to the business date.
CREATE TABLE IF NOT EXISTS operations (
    id INTEGER PRIMARY KEY,
    source TEXT NOT NULL,
    account TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('receipt','sale')),
    external_id TEXT NOT NULL,
    UNIQUE (source, account, kind, external_id)
);
CREATE TABLE IF NOT EXISTS operation_revisions (
    operation_id INTEGER NOT NULL REFERENCES operations,
    revision INTEGER NOT NULL CHECK(revision > 0),
    recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload TEXT NOT NULL,
    PRIMARY KEY (operation_id, revision)
);
CREATE TABLE IF NOT EXISTS receipts (
    id INTEGER PRIMARY KEY REFERENCES operations,
    occurred_at TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_cost_minor INTEGER NOT NULL CHECK(unit_cost_minor >= 0)
);
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY REFERENCES operations,
    occurred_at TEXT NOT NULL,
    product_id INTEGER NOT NULL REFERENCES products,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses,
    marketplace_id INTEGER NOT NULL REFERENCES marketplaces,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_price_minor INTEGER NOT NULL CHECK(unit_price_minor >= 0)
);
CREATE TABLE IF NOT EXISTS financial_operations (
    sale_id INTEGER NOT NULL REFERENCES sales,
    category TEXT NOT NULL CHECK(category IN ('commission','logistics','advertising')),
    amount_minor INTEGER NOT NULL CHECK(amount_minor >= 0),
    PRIMARY KEY(sale_id,category)
);
CREATE TABLE IF NOT EXISTS fifo_allocations (
    sale_id INTEGER NOT NULL REFERENCES sales,
    receipt_id INTEGER NOT NULL REFERENCES receipts,
    quantity INTEGER NOT NULL CHECK(quantity > 0),
    unit_cost_minor INTEGER NOT NULL CHECK(unit_cost_minor >= 0),
    PRIMARY KEY(sale_id,receipt_id)
);
CREATE INDEX IF NOT EXISTS ix_lots ON receipts(product_id,warehouse_id,occurred_at,id);
CREATE INDEX IF NOT EXISTS ix_sales ON sales(product_id,warehouse_id,occurred_at,id);
CREATE INDEX IF NOT EXISTS ix_period ON sales(occurred_at,marketplace_id,product_id);
CREATE INDEX IF NOT EXISTS ix_consumed ON fifo_allocations(receipt_id);
