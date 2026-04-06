-- StockFlow Database Schema (PostgreSQL)
-- ========================================


-- Companies using the platform
CREATE TABLE companies (
    id          BIGSERIAL PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- Warehouses belong to a company
CREATE TABLE warehouses (
    id          BIGSERIAL PRIMARY KEY,
    company_id  BIGINT NOT NULL REFERENCES companies(id),
    name        VARCHAR(255) NOT NULL,
    address     TEXT,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_warehouses_company ON warehouses(company_id);


-- Product categories for organizing and threshold rules
CREATE TABLE product_categories (
    id                  BIGSERIAL PRIMARY KEY,
    company_id          BIGINT NOT NULL REFERENCES companies(id),
    name                VARCHAR(255) NOT NULL,
    low_stock_threshold INT NOT NULL DEFAULT 10,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_categories_company ON product_categories(company_id);


-- Products belong to a company, NOT to a warehouse
CREATE TABLE products (
    id                          BIGSERIAL PRIMARY KEY,
    company_id                  BIGINT NOT NULL REFERENCES companies(id),
    category_id                 BIGINT REFERENCES product_categories(id),
    name                        VARCHAR(255) NOT NULL,
    sku                         VARCHAR(100) NOT NULL,
    description                 TEXT,
    price                       NUMERIC(12,2) NOT NULL CHECK (price >= 0),
    is_bundle                   BOOLEAN NOT NULL DEFAULT FALSE,
    is_active                   BOOLEAN NOT NULL DEFAULT TRUE,
    low_stock_threshold_override INT,  -- per-product override of category threshold
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_products_sku UNIQUE (sku)
);
CREATE INDEX idx_products_company  ON products(company_id);
CREATE INDEX idx_products_sku      ON products(sku);
CREATE INDEX idx_products_category ON products(category_id);


-- Bundle composition: which products make up a bundle
CREATE TABLE bundle_items (
    id              BIGSERIAL PRIMARY KEY,
    bundle_id       BIGINT NOT NULL REFERENCES products(id),
    component_id    BIGINT NOT NULL REFERENCES products(id),
    quantity        INT NOT NULL CHECK (quantity > 0),

    CONSTRAINT uq_bundle_component UNIQUE (bundle_id, component_id),
    CONSTRAINT chk_no_self_ref     CHECK  (bundle_id != component_id)
);
CREATE INDEX idx_bundle_items_bundle ON bundle_items(bundle_id);


-- Current inventory: one row per product per warehouse
CREATE TABLE inventory (
    id              BIGSERIAL PRIMARY KEY,
    product_id      BIGINT NOT NULL REFERENCES products(id),
    warehouse_id    BIGINT NOT NULL REFERENCES warehouses(id),
    quantity        INT NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_inventory_product_warehouse UNIQUE (product_id, warehouse_id)
);
CREATE INDEX idx_inventory_warehouse ON inventory(warehouse_id);
CREATE INDEX idx_inventory_low_stock ON inventory(product_id, quantity);


-- Audit log: every inventory change is recorded (append-only)
CREATE TABLE inventory_transactions (
    id               BIGSERIAL PRIMARY KEY,
    inventory_id     BIGINT NOT NULL REFERENCES inventory(id),
    product_id       BIGINT NOT NULL REFERENCES products(id),
    warehouse_id     BIGINT NOT NULL REFERENCES warehouses(id),
    quantity_change  INT NOT NULL,           -- positive = inbound, negative = outbound
    quantity_after   INT NOT NULL,
    transaction_type VARCHAR(50) NOT NULL,   -- 'sale', 'purchase', 'transfer', 'adjustment', 'return'
    reference_id     VARCHAR(255),           -- e.g., order ID, PO number
    notes            TEXT,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_by       BIGINT                  -- user who made the change
);
CREATE INDEX idx_inv_txn_product   ON inventory_transactions(product_id);
CREATE INDEX idx_inv_txn_warehouse ON inventory_transactions(warehouse_id);
CREATE INDEX idx_inv_txn_created   ON inventory_transactions(created_at);
CREATE INDEX idx_inv_txn_type      ON inventory_transactions(transaction_type);


-- Suppliers
CREATE TABLE suppliers (
    id              BIGSERIAL PRIMARY KEY,
    company_id      BIGINT NOT NULL REFERENCES companies(id),
    name            VARCHAR(255) NOT NULL,
    contact_email   VARCHAR(255),
    contact_phone   VARCHAR(50),
    address         TEXT,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_suppliers_company ON suppliers(company_id);


-- Many-to-many: which suppliers provide which products
CREATE TABLE product_suppliers (
    id              BIGSERIAL PRIMARY KEY,
    product_id      BIGINT NOT NULL REFERENCES products(id),
    supplier_id     BIGINT NOT NULL REFERENCES suppliers(id),
    unit_cost       NUMERIC(12,2),           -- cost from this supplier
    lead_time_days  INT,                     -- how long delivery takes
    is_preferred    BOOLEAN NOT NULL DEFAULT FALSE,

    CONSTRAINT uq_product_supplier UNIQUE (product_id, supplier_id)
);
CREATE INDEX idx_product_suppliers_product  ON product_suppliers(product_id);
CREATE INDEX idx_product_suppliers_supplier ON product_suppliers(supplier_id);
