-- ═══════════════════════════════════════════════════════════════════════════
-- PG-MCP Server: E-Commerce Seed Data
-- ═══════════════════════════════════════════════════════════════════════════

-- ─────────────────────────────────────────────────────────────────────────────
-- Customers Table
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    address_line1 VARCHAR(255),
    address_line2 VARCHAR(255),
    city VARCHAR(100),
    state VARCHAR(100),
    postal_code VARCHAR(20),
    country VARCHAR(100) DEFAULT 'USA',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_customers_email ON customers(email);
CREATE INDEX idx_customers_created_at ON customers(created_at);

-- ─────────────────────────────────────────────────────────────────────────────
-- Products Table
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    category VARCHAR(100),
    price DECIMAL(10, 2) NOT NULL CHECK (price >= 0),
    cost DECIMAL(10, 2) CHECK (cost >= 0),
    stock_quantity INTEGER NOT NULL DEFAULT 0 CHECK (stock_quantity >= 0),
    weight_kg DECIMAL(8, 3),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_products_sku ON products(sku);
CREATE INDEX idx_products_category ON products(category);
CREATE INDEX idx_products_is_active ON products(is_active);

-- ─────────────────────────────────────────────────────────────────────────────
-- Orders Table
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    order_number VARCHAR(50) NOT NULL UNIQUE,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,
    status VARCHAR(50) NOT NULL DEFAULT 'pending' 
        CHECK (status IN ('pending', 'confirmed', 'processing', 'shipped', 'delivered', 'cancelled', 'refunded')),
    subtotal DECIMAL(12, 2) NOT NULL CHECK (subtotal >= 0),
    tax_amount DECIMAL(12, 2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
    shipping_amount DECIMAL(12, 2) NOT NULL DEFAULT 0 CHECK (shipping_amount >= 0),
    discount_amount DECIMAL(12, 2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
    total_amount DECIMAL(12, 2) NOT NULL CHECK (total_amount >= 0),
    shipping_address TEXT,
    notes TEXT,
    ordered_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    shipped_at TIMESTAMP WITH TIME ZONE,
    delivered_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_orders_customer_id ON orders(customer_id);
CREATE INDEX idx_orders_status ON orders(status);
CREATE INDEX idx_orders_ordered_at ON orders(ordered_at);
CREATE INDEX idx_orders_order_number ON orders(order_number);

-- ─────────────────────────────────────────────────────────────────────────────
-- Order Items Table
-- ─────────────────────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS order_items (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(10, 2) NOT NULL CHECK (unit_price >= 0),
    total_price DECIMAL(12, 2) NOT NULL CHECK (total_price >= 0),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_order_items_order_id ON order_items(order_id);
CREATE INDEX idx_order_items_product_id ON order_items(product_id);

-- ═══════════════════════════════════════════════════════════════════════════
-- SEED DATA
-- ═══════════════════════════════════════════════════════════════════════════

-- ─────────────────────────────────────────────────────────────────────────────
-- Seed Customers
-- ─────────────────────────────────────────────────────────────────────────────

INSERT INTO customers (email, first_name, last_name, phone, address_line1, city, state, postal_code, country) VALUES
    ('john.smith@example.com', 'John', 'Smith', '+1-555-0101', '123 Oak Street', 'San Francisco', 'CA', '94102', 'USA'),
    ('sarah.johnson@example.com', 'Sarah', 'Johnson', '+1-555-0102', '456 Pine Avenue', 'Los Angeles', 'CA', '90001', 'USA'),
    ('michael.williams@example.com', 'Michael', 'Williams', '+1-555-0103', '789 Maple Drive', 'Seattle', 'WA', '98101', 'USA'),
    ('emily.brown@example.com', 'Emily', 'Brown', '+1-555-0104', '321 Cedar Lane', 'Austin', 'TX', '78701', 'USA'),
    ('david.jones@example.com', 'David', 'Jones', '+1-555-0105', '654 Birch Road', 'Denver', 'CO', '80201', 'USA'),
    ('lisa.miller@example.com', 'Lisa', 'Miller', '+1-555-0106', '987 Elm Court', 'Chicago', 'IL', '60601', 'USA'),
    ('james.davis@example.com', 'James', 'Davis', '+1-555-0107', '147 Walnut Blvd', 'Boston', 'MA', '02101', 'USA');

-- ─────────────────────────────────────────────────────────────────────────────
-- Seed Products
-- ─────────────────────────────────────────────────────────────────────────────

INSERT INTO products (sku, name, description, category, price, cost, stock_quantity, weight_kg, is_active) VALUES
    ('LAPTOP-PRO-15', 'ProBook Laptop 15"', 'High-performance laptop with 15" display, 16GB RAM, 512GB SSD', 'Electronics', 1299.99, 850.00, 50, 2.1, TRUE),
    ('PHONE-ULTRA-X', 'UltraPhone X', 'Flagship smartphone with 6.7" AMOLED display, 256GB storage', 'Electronics', 999.99, 650.00, 100, 0.21, TRUE),
    ('HEADPHONES-NC', 'NoiseGuard Pro Headphones', 'Premium wireless headphones with active noise cancellation', 'Electronics', 349.99, 180.00, 75, 0.32, TRUE),
    ('KEYBOARD-MECH', 'MechType Keyboard', 'Mechanical gaming keyboard with RGB backlight', 'Accessories', 149.99, 65.00, 200, 1.1, TRUE),
    ('MOUSE-ERGO', 'ErgoGlide Mouse', 'Ergonomic wireless mouse with precision tracking', 'Accessories', 79.99, 35.00, 150, 0.12, TRUE),
    ('MONITOR-4K', 'CrystalView 4K Monitor', '32" 4K UHD monitor with HDR support', 'Electronics', 599.99, 380.00, 30, 8.5, TRUE),
    ('TABLET-AIR', 'AirTab Pro', '10.9" tablet with M1 chip, 128GB storage', 'Electronics', 749.99, 500.00, 45, 0.46, TRUE),
    ('CHARGER-FAST', 'PowerRush Charger', '100W USB-C fast charger with multiple ports', 'Accessories', 59.99, 25.00, 300, 0.25, TRUE);

-- ─────────────────────────────────────────────────────────────────────────────
-- Seed Orders
-- ─────────────────────────────────────────────────────────────────────────────

INSERT INTO orders (order_number, customer_id, status, subtotal, tax_amount, shipping_amount, discount_amount, total_amount, shipping_address, ordered_at) VALUES
    ('ORD-2024-00001', 1, 'delivered', 1649.98, 148.50, 0.00, 50.00, 1748.48, '123 Oak Street, San Francisco, CA 94102', '2024-01-15 10:30:00+00'),
    ('ORD-2024-00002', 2, 'shipped', 999.99, 90.00, 15.00, 0.00, 1104.99, '456 Pine Avenue, Los Angeles, CA 90001', '2024-01-20 14:45:00+00'),
    ('ORD-2024-00003', 3, 'processing', 429.98, 38.70, 10.00, 20.00, 458.68, '789 Maple Drive, Seattle, WA 98101', '2024-01-25 09:15:00+00'),
    ('ORD-2024-00004', 1, 'confirmed', 749.99, 67.50, 0.00, 0.00, 817.49, '123 Oak Street, San Francisco, CA 94102', '2024-02-01 16:00:00+00'),
    ('ORD-2024-00005', 4, 'pending', 1899.98, 171.00, 0.00, 100.00, 1970.98, '321 Cedar Lane, Austin, TX 78701', '2024-02-05 11:20:00+00'),
    ('ORD-2024-00006', 5, 'delivered', 209.98, 18.90, 8.00, 0.00, 236.88, '654 Birch Road, Denver, CO 80201', '2024-02-08 08:45:00+00'),
    ('ORD-2024-00007', 6, 'cancelled', 599.99, 54.00, 0.00, 0.00, 653.99, '987 Elm Court, Chicago, IL 60601', '2024-02-10 13:30:00+00');

-- ─────────────────────────────────────────────────────────────────────────────
-- Seed Order Items
-- ─────────────────────────────────────────────────────────────────────────────

INSERT INTO order_items (order_id, product_id, quantity, unit_price, total_price) VALUES
    -- Order 1: Laptop + Headphones
    (1, 1, 1, 1299.99, 1299.99),
    (1, 3, 1, 349.99, 349.99),
    -- Order 2: Phone
    (2, 2, 1, 999.99, 999.99),
    -- Order 3: Keyboard + Mouse
    (3, 4, 1, 149.99, 149.99),
    (3, 5, 1, 79.99, 79.99),
    (3, 8, 2, 59.99, 119.98),
    -- Order 4: Tablet
    (4, 7, 1, 749.99, 749.99),
    -- Order 5: Laptop + Monitor
    (5, 1, 1, 1299.99, 1299.99),
    (5, 6, 1, 599.99, 599.99),
    -- Order 6: Keyboard + Mouse
    (6, 4, 1, 149.99, 149.99),
    (6, 8, 1, 59.99, 59.99),
    -- Order 7: Monitor (cancelled)
    (7, 6, 1, 599.99, 599.99);

-- ═══════════════════════════════════════════════════════════════════════════
-- END OF SEED DATA
-- ═══════════════════════════════════════════════════════════════════════════
