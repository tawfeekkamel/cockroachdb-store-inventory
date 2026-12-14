CREATE DATABASE IF NOT EXISTS store;
SET database = store;

CREATE TYPE IF NOT EXISTS user_role      AS ENUM ('customer', 'seller', 'admin');
CREATE TYPE IF NOT EXISTS seller_status  AS ENUM ('pending', 'active', 'suspended');
CREATE TYPE IF NOT EXISTS cart_status    AS ENUM ('active', 'converted', 'abandoned');
CREATE TYPE IF NOT EXISTS order_status   AS ENUM ('pending', 'paid', 'shipped', 'delivered', 'cancelled');
CREATE TYPE IF NOT EXISTS payment_status AS ENUM ('pending', 'completed', 'failed', 'refunded');
CREATE TYPE IF NOT EXISTS shipment_status AS ENUM ('preparing', 'in_transit', 'delivered', 'returned');

CREATE TABLE users (
    user_id       UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    first_name    VARCHAR(50)  NOT NULL,
    last_name     VARCHAR(50)  NOT NULL,
    email         VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          user_role    NOT NULL DEFAULT 'customer',
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE sellers (
    seller_id      UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        UUID          NOT NULL UNIQUE
                   REFERENCES users (user_id) ON DELETE CASCADE,
    store_name     VARCHAR(100)  NOT NULL,
    business_email VARCHAR(100)  NOT NULL,
    status         seller_status NOT NULL DEFAULT 'pending'
);

CREATE TABLE addresses (
    address_id  UUID         PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID         NOT NULL
                REFERENCES users (user_id) ON DELETE CASCADE,
    city        VARCHAR(50)  NOT NULL,
    street      VARCHAR(100) NOT NULL,
    postal_code VARCHAR(15),
    country     VARCHAR(50)  NOT NULL,
    INDEX idx_addresses_user (user_id)
);

CREATE TABLE categories (
    category_id   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    category_name VARCHAR(50) NOT NULL UNIQUE,
    description   TEXT
);

CREATE TABLE products (
    product_id   UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    seller_id    UUID          NOT NULL REFERENCES sellers (seller_id),
    category_id  UUID          NOT NULL REFERENCES categories (category_id),
    product_name VARCHAR(100)  NOT NULL,
    description  TEXT,
    price        DECIMAL(10,2) NOT NULL CHECK (price >= 0),
    brand        VARCHAR(50),
    is_active    BOOL          NOT NULL DEFAULT true,
    INDEX idx_products_seller   (seller_id),
    INDEX idx_products_category (category_id) STORING (product_name, price)
);

CREATE TABLE inventory (
    product_id   UUID        PRIMARY KEY
                 REFERENCES products (product_id) ON DELETE CASCADE,
    quantity     INT         NOT NULL CHECK (quantity >= 0),
    last_updated TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE carts (
    cart_id    UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID        NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    status     cart_status NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    INDEX idx_carts_user (user_id)
);
-- One active cart per user
CREATE UNIQUE INDEX one_active_cart_per_user ON carts (user_id) WHERE status = 'active';

CREATE TABLE cart_items (
    cart_id    UUID NOT NULL REFERENCES carts (cart_id)       ON DELETE CASCADE,
    product_id UUID NOT NULL REFERENCES products (product_id),
    quantity   INT  NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (cart_id, product_id),
    INDEX idx_cart_items_product (product_id)
);

CREATE TABLE wishlists (
    wishlist_id UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID        NOT NULL REFERENCES users (user_id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    INDEX idx_wishlists_user (user_id)
);

CREATE TABLE wishlist_items (
    wishlist_id UUID        NOT NULL REFERENCES wishlists (wishlist_id) ON DELETE CASCADE,
    product_id  UUID        NOT NULL REFERENCES products (product_id),
    date_added  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (wishlist_id, product_id),
    INDEX idx_wishlist_items_product (product_id)
);

CREATE TABLE orders (
    order_id        UUID          PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID          NOT NULL REFERENCES users (user_id),
    address_id      UUID          NOT NULL REFERENCES addresses (address_id),
    order_date      TIMESTAMPTZ   NOT NULL DEFAULT now(),
    status          order_status  NOT NULL DEFAULT 'pending',
    total_amount    DECIMAL(12,2) NOT NULL CHECK (total_amount >= 0),
    idempotency_key UUID          NOT NULL UNIQUE,
    INDEX idx_orders_user    (user_id, order_date DESC),
    INDEX idx_orders_address (address_id)
);
-- Hash-sharded to avoid a write hotspot on time-ordered inserts
CREATE INDEX idx_orders_date ON orders (order_date) USING HASH;

CREATE TABLE order_details (
    order_id    UUID          NOT NULL REFERENCES orders (order_id) ON DELETE CASCADE,
    product_id  UUID          NOT NULL REFERENCES products (product_id),
    quantity    INT           NOT NULL CHECK (quantity > 0),
    unit_price  DECIMAL(10,2) NOT NULL CHECK (unit_price >= 0),
    discount    DECIMAL(10,2) NOT NULL DEFAULT 0 CHECK (discount >= 0),
    total_price DECIMAL(12,2) AS (quantity * unit_price - discount) STORED,
    PRIMARY KEY (order_id, product_id),
    INDEX idx_order_details_product (product_id)
);

CREATE TABLE payments (
    payment_id      UUID           PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id        UUID           NOT NULL REFERENCES orders (order_id),
    amount          DECIMAL(12,2)  NOT NULL CHECK (amount >= 0),
    payment_method  VARCHAR(20)    NOT NULL,
    status          payment_status NOT NULL DEFAULT 'pending',
    payment_date    TIMESTAMPTZ    NOT NULL DEFAULT now(),
    idempotency_key UUID           NOT NULL UNIQUE,
    INDEX idx_payments_order (order_id)
);

CREATE TABLE shipments (
    shipment_id     UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    order_id        UUID            NOT NULL REFERENCES orders (order_id),
    seller_id       UUID            NOT NULL REFERENCES sellers (seller_id),
    tracking_number VARCHAR(50),
    carrier         VARCHAR(30),
    status          shipment_status NOT NULL DEFAULT 'preparing',
    shipment_date   TIMESTAMPTZ,
    delivery_date   TIMESTAMPTZ,
    INDEX idx_shipments_order  (order_id),
    INDEX idx_shipments_seller (seller_id)
);

-- 3 replicas per range
ALTER DATABASE store CONFIGURE ZONE USING num_replicas = 3;
ALTER TABLE inventory CONFIGURE ZONE USING gc.ttlseconds = 600;
ALTER TABLE cart_items CONFIGURE ZONE USING gc.ttlseconds = 600;
