-- One verified synthetic dataset per database; amounts are integer USD cents.
CREATE TABLE source_dataset (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    source_sha256 TEXT NOT NULL CHECK (length(source_sha256) = 64),
    manifest_json TEXT NOT NULL
) STRICT;
CREATE TABLE product (
    product_id TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    price_cents INTEGER NOT NULL CHECK (price_cents > 0),
    cost_cents INTEGER NOT NULL CHECK (cost_cents >= 0 AND cost_cents <= price_cents)
) STRICT;
CREATE TABLE store (
    store_id TEXT PRIMARY KEY,
    region TEXT NOT NULL UNIQUE
) STRICT;
CREATE TABLE sales_fact (
    sale_id TEXT PRIMARY KEY CHECK (sale_id GLOB 'SALE-[0-9][0-9][0-9][0-9][0-9][0-9]'),
    sold_on TEXT NOT NULL CHECK (date(sold_on, '+0 days') IS NOT NULL
        AND date(sold_on, '+0 days') = sold_on
        AND sold_on BETWEEN '2024-01-01' AND '2025-12-31'),
    store_id TEXT NOT NULL REFERENCES store(store_id),
    product_id TEXT NOT NULL REFERENCES product(product_id),
    channel TEXT NOT NULL CHECK (channel IN ('online','store')),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 20),
    returned_quantity INTEGER NOT NULL CHECK (returned_quantity BETWEEN 0 AND quantity),
    discount_cents INTEGER NOT NULL CHECK (discount_cents >= 0)
) STRICT;
CREATE TRIGGER enforce_discount_insert BEFORE INSERT ON sales_fact
WHEN NEW.discount_cents > (SELECT price_cents / 2 FROM product WHERE product_id = NEW.product_id)
BEGIN
    SELECT RAISE(ABORT, 'discount exceeds catalog limit');
END;
CREATE TRIGGER enforce_discount_update BEFORE UPDATE OF product_id, discount_cents ON sales_fact
WHEN NEW.discount_cents > (SELECT price_cents / 2 FROM product WHERE product_id = NEW.product_id)
BEGIN
    SELECT RAISE(ABORT, 'discount exceeds catalog limit');
END;
CREATE INDEX sales_date_idx ON sales_fact(sold_on);
CREATE INDEX sales_store_date_idx ON sales_fact(store_id, sold_on);
CREATE INDEX sales_product_date_idx ON sales_fact(product_id, sold_on);
CREATE INDEX sales_channel_date_idx ON sales_fact(channel, sold_on);
CREATE VIEW sales_line_metrics AS
SELECT f.sale_id, f.sold_on, f.store_id, s.region, f.product_id, p.category, f.channel,
       f.quantity AS gross_units, f.returned_quantity AS returned_units,
       f.quantity - f.returned_quantity AS net_units,
       (f.quantity - f.returned_quantity) * (p.price_cents - f.discount_cents) AS net_revenue_cents,
       (f.quantity - f.returned_quantity) * p.cost_cents AS net_cost_cents,
       (f.quantity - f.returned_quantity) * (p.price_cents - f.discount_cents - p.cost_cents) AS gross_profit_cents
FROM sales_fact AS f
JOIN product AS p ON p.product_id = f.product_id
JOIN store AS s ON s.store_id = f.store_id;
