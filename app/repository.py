"""Database repository implementing full CRUD and transactional store workflows."""

from __future__ import annotations

import hashlib
import os
import uuid
from decimal import Decimal
from typing import Any, Callable
from uuid import UUID

import psycopg

from app.db.pool import FailoverConnectionManager
from app.db.resilience import (
    TransactionMetrics,
    derive_payment_idempotency_key,
    is_idempotency_conflict,
    run_transaction,
)


class NotFoundError(LookupError):
    """Raised when a requested entity does not exist."""


class ConflictError(ValueError):
    """Raised on uniqueness or state conflicts (e.g., duplicate email)."""


class InsufficientStockError(ValueError):
    """Raised when inventory cannot satisfy the requested order quantity."""


class EmptyCartError(ValueError):
    """Raised when checking out an empty cart."""


def _hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=bytes.fromhex(salt),
        n=16384,
        r=8,
        p=1,
    ).hex()
    return f"scrypt${salt}${digest}"


class StoreRepository:
    """Data-access and transactional service layer for the Commercial Store on CockroachDB."""

    def __init__(
        self,
        manager: FailoverConnectionManager,
        metrics: TransactionMetrics | None = None,
    ) -> None:
        self.manager = manager
        self.metrics = metrics or TransactionMetrics()

    def _tx(
        self,
        op: Callable[[psycopg.Connection], Any],
        *,
        after_commit_hook: Callable[[], None] | None = None,
    ) -> Any:
        return run_transaction(
            self.manager,
            op,
            metrics=self.metrics,
            after_commit_hook=after_commit_hook,
        )

    # ------------------------------------------------------------------
    # Users & Addresses
    # ------------------------------------------------------------------
    def create_user(
        self,
        *,
        first_name: str,
        last_name: str,
        email: str,
        password: str,
        role: str = "customer",
    ) -> dict[str, Any]:
        pw_hash = _hash_password(password)

        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                INSERT INTO users (first_name, last_name, email, password_hash, role)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING user_id, first_name, last_name, email, role, created_at
                """,
                (first_name, last_name, email.lower(), pw_hash, role),
            ).fetchone()
            assert row is not None
            return row

        try:
            return self._tx(_op)
        except psycopg.errors.UniqueViolation as exc:
            raise ConflictError(f"Email already exists: {email}") from exc

    def get_user(self, user_id: UUID) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                SELECT user_id, first_name, last_name, email, role, created_at
                FROM users
                WHERE user_id = %s
                """,
                (user_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"User {user_id} not found")
            return row

        return self._tx(_op)

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        def _op(conn: psycopg.Connection) -> dict[str, Any] | None:
            return conn.execute(
                """
                SELECT user_id, first_name, last_name, email, role, created_at
                FROM users
                WHERE email = %s
                """,
                (email.lower(),),
            ).fetchone()

        return self._tx(_op)

    def list_users(self, limit: int = 50, offset: int = 0) -> list[dict[str, Any]]:
        def _op(conn: psycopg.Connection) -> list[dict[str, Any]]:
            return conn.execute(
                """
                SELECT user_id, first_name, last_name, email, role, created_at
                FROM users
                ORDER BY created_at DESC
                LIMIT %s OFFSET %s
                """,
                (limit, offset),
            ).fetchall()

        return self._tx(_op)

    def update_user(
        self,
        user_id: UUID,
        *,
        first_name: str | None = None,
        last_name: str | None = None,
        role: str | None = None,
    ) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                UPDATE users
                SET first_name = COALESCE(%s, first_name),
                    last_name  = COALESCE(%s, last_name),
                    role       = COALESCE(%s, role)
                WHERE user_id = %s
                RETURNING user_id, first_name, last_name, email, role, created_at
                """,
                (first_name, last_name, role, user_id),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"User {user_id} not found")
            return row

        return self._tx(_op)

    def delete_user(self, user_id: UUID) -> bool:
        def _op(conn: psycopg.Connection) -> bool:
            cur = conn.execute("DELETE FROM users WHERE user_id = %s", (user_id,))
            if cur.rowcount == 0:
                raise NotFoundError(f"User {user_id} not found")
            return True

        return self._tx(_op)

    def create_address(
        self,
        user_id: UUID,
        *,
        city: str,
        street: str,
        country: str,
        postal_code: str | None = None,
    ) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                INSERT INTO addresses (user_id, city, street, postal_code, country)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING address_id, user_id, city, street, postal_code, country
                """,
                (user_id, city, street, postal_code, country),
            ).fetchone()
            assert row is not None
            return row

        try:
            return self._tx(_op)
        except psycopg.errors.ForeignKeyViolation as exc:
            raise NotFoundError(f"User {user_id} not found") from exc

    def list_user_addresses(self, user_id: UUID) -> list[dict[str, Any]]:
        def _op(conn: psycopg.Connection) -> list[dict[str, Any]]:
            return conn.execute(
                """
                SELECT address_id, user_id, city, street, postal_code, country
                FROM addresses
                WHERE user_id = %s
                """,
                (user_id,),
            ).fetchall()

        return self._tx(_op)

    # ------------------------------------------------------------------
    # Sellers & Categories
    # ------------------------------------------------------------------
    def create_seller(
        self,
        *,
        user_id: UUID,
        store_name: str,
        business_email: str,
        status: str = "active",
    ) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                INSERT INTO sellers (user_id, store_name, business_email, status)
                VALUES (%s, %s, %s, %s)
                RETURNING seller_id, user_id, store_name, business_email, status
                """,
                (user_id, store_name, business_email.lower(), status),
            ).fetchone()
            assert row is not None
            return row

        try:
            return self._tx(_op)
        except psycopg.errors.UniqueViolation as exc:
            raise ConflictError(f"User {user_id} already has a seller profile") from exc
        except psycopg.errors.ForeignKeyViolation as exc:
            raise NotFoundError(f"User {user_id} not found") from exc

    def list_sellers(self) -> list[dict[str, Any]]:
        def _op(conn: psycopg.Connection) -> list[dict[str, Any]]:
            return conn.execute(
                """
                SELECT s.seller_id, s.user_id, s.store_name, s.business_email, s.status,
                       u.first_name, u.last_name
                FROM sellers s
                JOIN users u ON s.user_id = u.user_id
                ORDER BY s.store_name
                """
            ).fetchall()

        return self._tx(_op)

    def update_seller_status(self, seller_id: UUID, status: str) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                UPDATE sellers SET status = %s
                WHERE seller_id = %s
                RETURNING seller_id, user_id, store_name, business_email, status
                """,
                (status, seller_id),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Seller {seller_id} not found")
            return row

        return self._tx(_op)

    def create_category(
        self,
        *,
        category_name: str,
        description: str | None = None,
    ) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                INSERT INTO categories (category_name, description)
                VALUES (%s, %s)
                RETURNING category_id, category_name, description
                """,
                (category_name, description),
            ).fetchone()
            assert row is not None
            return row

        try:
            return self._tx(_op)
        except psycopg.errors.UniqueViolation as exc:
            raise ConflictError(f"Category '{category_name}' already exists") from exc

    def list_categories(self) -> list[dict[str, Any]]:
        def _op(conn: psycopg.Connection) -> list[dict[str, Any]]:
            return conn.execute(
                "SELECT category_id, category_name, description FROM categories ORDER BY category_name"
            ).fetchall()

        return self._tx(_op)

    # ------------------------------------------------------------------
    # Products & Inventory
    # ------------------------------------------------------------------
    def create_product(
        self,
        *,
        seller_id: UUID,
        category_id: UUID,
        product_name: str,
        price: Decimal,
        initial_quantity: int = 0,
        description: str | None = None,
        brand: str | None = None,
        is_active: bool = True,
    ) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            prod = conn.execute(
                """
                INSERT INTO products (seller_id, category_id, product_name, description, price, brand, is_active)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING product_id, seller_id, category_id, product_name, description, price, brand, is_active
                """,
                (seller_id, category_id, product_name, description, price, brand, is_active),
            ).fetchone()
            assert prod is not None
            inv = conn.execute(
                """
                INSERT INTO inventory (product_id, quantity)
                VALUES (%s, %s)
                RETURNING quantity, last_updated
                """,
                (prod["product_id"], initial_quantity),
            ).fetchone()
            assert inv is not None
            return {**prod, **inv}

        try:
            return self._tx(_op)
        except psycopg.errors.ForeignKeyViolation as exc:
            raise NotFoundError("Seller or Category not found") from exc

    def get_product(self, product_id: UUID) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                SELECT p.product_id, p.seller_id, s.store_name, p.category_id, c.category_name,
                       p.product_name, p.description, p.price, p.brand, p.is_active,
                       i.quantity, i.last_updated
                FROM products p
                JOIN inventory i ON p.product_id = i.product_id
                JOIN sellers s ON p.seller_id = s.seller_id
                JOIN categories c ON p.category_id = c.category_id
                WHERE p.product_id = %s
                """,
                (product_id,),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Product {product_id} not found")
            return row

        return self._tx(_op)

    def list_products(
        self,
        *,
        category_id: UUID | None = None,
        seller_id: UUID | None = None,
        active_only: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        def _op(conn: psycopg.Connection) -> list[dict[str, Any]]:
            clauses: list[str] = []
            params: list[Any] = []
            if active_only:
                clauses.append("p.is_active = true")
            if category_id is not None:
                clauses.append("p.category_id = %s")
                params.append(category_id)
            if seller_id is not None:
                clauses.append("p.seller_id = %s")
                params.append(seller_id)

            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            params.extend([limit, offset])
            return conn.execute(
                f"""
                SELECT p.product_id, p.seller_id, s.store_name, p.category_id, c.category_name,
                       p.product_name, p.description, p.price, p.brand, p.is_active,
                       i.quantity, i.last_updated
                FROM products p
                JOIN inventory i ON p.product_id = i.product_id
                JOIN sellers s ON p.seller_id = s.seller_id
                JOIN categories c ON p.category_id = c.category_id
                {where}
                ORDER BY p.product_name
                LIMIT %s OFFSET %s
                """,
                params,
            ).fetchall()

        return self._tx(_op)

    def update_product(
        self,
        product_id: UUID,
        *,
        product_name: str | None = None,
        description: str | None = None,
        price: Decimal | None = None,
        brand: str | None = None,
        is_active: bool | None = None,
    ) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                UPDATE products
                SET product_name = COALESCE(%s, product_name),
                    description  = COALESCE(%s, description),
                    price        = COALESCE(%s, price),
                    brand        = COALESCE(%s, brand),
                    is_active    = COALESCE(%s, is_active)
                WHERE product_id = %s
                RETURNING product_id, seller_id, category_id, product_name, description, price, brand, is_active
                """,
                (product_name, description, price, brand, is_active, product_id),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Product {product_id} not found")
            return row

        return self._tx(_op)

    def restock_inventory(self, product_id: UUID, delta: int) -> dict[str, Any]:
        if delta == 0:
            raise ValueError("Restock delta must be non-zero")

        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                UPDATE inventory
                SET quantity = quantity + %s, last_updated = now()
                WHERE product_id = %s AND quantity + %s >= 0
                RETURNING product_id, quantity, last_updated
                """,
                (delta, product_id, delta),
            ).fetchone()
            if row is not None:
                return row
            exists = conn.execute(
                "SELECT 1 FROM inventory WHERE product_id = %s",
                (product_id,),
            ).fetchone()
            if exists is None:
                raise NotFoundError(f"Product {product_id} not found")
            raise InsufficientStockError("Resulting inventory quantity cannot be negative")

        return self._tx(_op)

    def delete_product(self, product_id: UUID) -> bool:
        def _op(conn: psycopg.Connection) -> bool:
            cur = conn.execute("DELETE FROM products WHERE product_id = %s", (product_id,))
            if cur.rowcount == 0:
                raise NotFoundError(f"Product {product_id} not found")
            return True

        return self._tx(_op)

    # ------------------------------------------------------------------
    # Carts & Wishlists
    # ------------------------------------------------------------------
    def _ensure_active_cart(self, conn: psycopg.Connection, user_id: UUID) -> UUID:
        row = conn.execute(
            "SELECT cart_id FROM carts WHERE user_id = %s AND status = 'active'",
            (user_id,),
        ).fetchone()
        if row is not None:
            return row["cart_id"]
        created = conn.execute(
            """
            INSERT INTO carts (user_id, status)
            VALUES (%s, 'active')
            ON CONFLICT (user_id) WHERE status = 'active' DO NOTHING
            RETURNING cart_id
            """,
            (user_id,),
        ).fetchone()
        if created is not None:
            return created["cart_id"]
        row = conn.execute(
            "SELECT cart_id FROM carts WHERE user_id = %s AND status = 'active'",
            (user_id,),
        ).fetchone()
        assert row is not None
        return row["cart_id"]

    def upsert_cart_item(self, user_id: UUID, product_id: UUID, quantity: int) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            cart_id = self._ensure_active_cart(conn, user_id)
            row = conn.execute(
                """
                INSERT INTO cart_items (cart_id, product_id, quantity)
                VALUES (%s, %s, %s)
                ON CONFLICT (cart_id, product_id)
                DO UPDATE SET quantity = EXCLUDED.quantity
                RETURNING cart_id, product_id, quantity
                """,
                (cart_id, product_id, quantity),
            ).fetchone()
            assert row is not None
            return row

        try:
            return self._tx(_op)
        except psycopg.errors.ForeignKeyViolation as exc:
            raise NotFoundError("User or Product not found") from exc

    def remove_cart_item(self, user_id: UUID, product_id: UUID) -> bool:
        def _op(conn: psycopg.Connection) -> bool:
            cart = conn.execute(
                "SELECT cart_id FROM carts WHERE user_id = %s AND status = 'active'",
                (user_id,),
            ).fetchone()
            if cart is None:
                return False
            cur = conn.execute(
                "DELETE FROM cart_items WHERE cart_id = %s AND product_id = %s",
                (cart["cart_id"], product_id),
            )
            return cur.rowcount > 0

        return self._tx(_op)

    def get_cart_details(self, user_id: UUID) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            cart = conn.execute(
                "SELECT cart_id, user_id, status, created_at FROM carts WHERE user_id = %s AND status = 'active'",
                (user_id,),
            ).fetchone()
            if cart is None:
                return {"cart_id": None, "user_id": user_id, "status": "active", "items": [], "subtotal": Decimal("0.00")}
            items = conn.execute(
                """
                SELECT ci.product_id, p.product_name, p.price, ci.quantity,
                       (p.price * ci.quantity) AS line_total
                FROM cart_items ci
                JOIN products p ON ci.product_id = p.product_id
                WHERE ci.cart_id = %s
                ORDER BY p.product_name
                """,
                (cart["cart_id"],),
            ).fetchall()
            subtotal = sum((item["line_total"] for item in items), Decimal("0.00"))
            return {**cart, "items": items, "subtotal": subtotal}

        return self._tx(_op)

    def add_wishlist_item(self, user_id: UUID, product_id: UUID) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            wl = conn.execute(
                "SELECT wishlist_id FROM wishlists WHERE user_id = %s ORDER BY created_at LIMIT 1",
                (user_id,),
            ).fetchone()
            if wl is None:
                wl = conn.execute(
                    "INSERT INTO wishlists (user_id) VALUES (%s) RETURNING wishlist_id",
                    (user_id,),
                ).fetchone()
                assert wl is not None
            row = conn.execute(
                """
                INSERT INTO wishlist_items (wishlist_id, product_id)
                VALUES (%s, %s)
                ON CONFLICT (wishlist_id, product_id) DO UPDATE SET date_added = wishlist_items.date_added
                RETURNING wishlist_id, product_id, date_added
                """,
                (wl["wishlist_id"], product_id),
            ).fetchone()
            assert row is not None
            return row

        try:
            return self._tx(_op)
        except psycopg.errors.ForeignKeyViolation as exc:
            raise NotFoundError("User or Product not found") from exc

    def remove_wishlist_item(self, user_id: UUID, product_id: UUID) -> bool:
        def _op(conn: psycopg.Connection) -> bool:
            cur = conn.execute(
                """
                DELETE FROM wishlist_items wi
                USING wishlists w
                WHERE wi.wishlist_id = w.wishlist_id
                  AND w.user_id = %s
                  AND wi.product_id = %s
                """,
                (user_id, product_id),
            )
            return cur.rowcount > 0

        return self._tx(_op)

    def get_wishlist_details(self, user_id: UUID) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            wl = conn.execute(
                "SELECT wishlist_id, user_id, created_at FROM wishlists WHERE user_id = %s ORDER BY created_at LIMIT 1",
                (user_id,),
            ).fetchone()
            if wl is None:
                return {"wishlist_id": None, "user_id": user_id, "items": []}
            items = conn.execute(
                """
                SELECT wi.product_id, p.product_name, p.price, wi.date_added
                FROM wishlist_items wi
                JOIN products p ON wi.product_id = p.product_id
                WHERE wi.wishlist_id = %s
                ORDER BY wi.date_added DESC
                """,
                (wl["wishlist_id"],),
            ).fetchall()
            return {**wl, "items": items}

        return self._tx(_op)

    # ------------------------------------------------------------------
    # Flagship ACID Checkout + Idempotent Sends + Order Lifecycle
    # ------------------------------------------------------------------
    def _fetch_order_bundle(self, conn: psycopg.Connection, order_id: UUID) -> dict[str, Any] | None:
        order = conn.execute(
            """
            SELECT order_id, user_id, address_id, order_date, status, total_amount, idempotency_key
            FROM orders
            WHERE order_id = %s
            """,
            (order_id,),
        ).fetchone()
        if order is None:
            return None
        details = conn.execute(
            """
            SELECT od.order_id, od.product_id, p.product_name, od.quantity, od.unit_price, od.discount, od.total_price
            FROM order_details od
            JOIN products p ON od.product_id = p.product_id
            WHERE od.order_id = %s
            ORDER BY p.product_name
            """,
            (order_id,),
        ).fetchall()
        payments = conn.execute(
            """
            SELECT payment_id, order_id, amount, payment_method, status, payment_date, idempotency_key
            FROM payments
            WHERE order_id = %s
            """,
            (order_id,),
        ).fetchall()
        shipments = conn.execute(
            """
            SELECT shipment_id, order_id, seller_id, tracking_number, carrier, status, shipment_date, delivery_date
            FROM shipments
            WHERE order_id = %s
            """,
            (order_id,),
        ).fetchall()
        return {**order, "items": details, "payments": payments, "shipments": shipments}

    def place_order(
        self,
        *,
        user_id: UUID,
        address_id: UUID,
        payment_method: str = "card",
        from_cart: bool = False,
        items: list[dict[str, Any]] | None = None,
        idempotency_key: UUID | None = None,
        after_commit_hook: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        """Atomically reserve stock, create order + details + payment + shipments.

        Idempotency:
        - Generates a UUID ``idempotency_key`` if omitted, or reuses the caller's key.
        - Inserts the ``orders`` header FIRST with ``ON CONFLICT (idempotency_key) DO NOTHING``.
          If a prior attempt already committed this key (including after an ambiguous
          network disconnect), no inventory is touched and the existing order is returned
          with ``idempotent_replay=True``.
        """
        idem_key = idempotency_key or uuid.uuid4()
        pay_idem_key = derive_payment_idempotency_key(idem_key)
        raw_items = list(items or [])

        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            # 1. Fast path idempotency check
            existing = conn.execute(
                "SELECT order_id FROM orders WHERE idempotency_key = %s",
                (idem_key,),
            ).fetchone()
            if existing is not None:
                bundle = self._fetch_order_bundle(conn, existing["order_id"])
                assert bundle is not None
                self.metrics.record_idempotent_replay()
                return {**bundle, "idempotent_replay": True}

            # 2. Resolve items (either from active cart or explicit payload)
            cart_id: UUID | None = None
            resolved_items: list[dict[str, Any]]
            if from_cart:
                cart = conn.execute(
                    "SELECT cart_id FROM carts WHERE user_id = %s AND status = 'active'",
                    (user_id,),
                ).fetchone()
                if cart is None:
                    raise EmptyCartError("User has no active cart")
                cart_id = cart["cart_id"]
                cart_rows = conn.execute(
                    "SELECT product_id, quantity FROM cart_items WHERE cart_id = %s",
                    (cart_id,),
                ).fetchall()
                if not cart_rows:
                    raise EmptyCartError("Active cart is empty")
                resolved_items = [
                    {"product_id": r["product_id"], "quantity": int(r["quantity"]), "discount": Decimal("0.00")}
                    for r in cart_rows
                ]
            else:
                if not raw_items:
                    raise ValueError("Order must contain at least one item when from_cart is False")
                resolved_items = [
                    {
                        "product_id": i["product_id"],
                        "quantity": int(i["quantity"]),
                        "discount": Decimal(str(i.get("discount", "0.00"))),
                    }
                    for i in raw_items
                ]

            # Aggregate duplicate product_ids and sort deterministically to minimize lock deadlocks
            merged: dict[UUID, dict[str, Any]] = {}
            for line in resolved_items:
                pid = line["product_id"]
                if pid in merged:
                    merged[pid]["quantity"] += line["quantity"]
                    merged[pid]["discount"] += line["discount"]
                else:
                    merged[pid] = dict(line)
            ordered_pids = sorted(merged.keys(), key=str)

            # 3. Lock inventory + read authoritative prices
            locked_rows = conn.execute(
                """
                SELECT p.product_id, p.seller_id, p.product_name, p.price, p.is_active, i.quantity
                FROM products p
                JOIN inventory i ON p.product_id = i.product_id
                WHERE p.product_id = ANY(%s)
                ORDER BY p.product_id
                FOR UPDATE
                """,
                (ordered_pids,),
            ).fetchall()
            by_pid = {r["product_id"]: r for r in locked_rows}

            if len(by_pid) != len(ordered_pids):
                missing = [str(pid) for pid in ordered_pids if pid not in by_pid]
                raise NotFoundError(f"Products not found: {', '.join(missing)}")

            total_amount = Decimal("0.00")
            sellers_in_order: set[UUID] = set()
            for pid in ordered_pids:
                prod = by_pid[pid]
                req_qty = merged[pid]["quantity"]
                discount = merged[pid]["discount"]
                if not prod["is_active"]:
                    raise ConflictError(f"Product {prod['product_name']} is inactive")
                if int(prod["quantity"]) < req_qty:
                    raise InsufficientStockError(
                        f"Insufficient stock for {prod['product_name']}: requested {req_qty}, available {prod['quantity']}"
                    )
                line_total = (Decimal(prod["price"]) * req_qty) - discount
                if line_total < 0:
                    raise ValueError("Discount cannot exceed line subtotal")
                total_amount += line_total
                sellers_in_order.add(prod["seller_id"])

            # 4. Claim idempotency key on orders BEFORE mutating stock
            inserted = conn.execute(
                """
                INSERT INTO orders (user_id, address_id, status, total_amount, idempotency_key)
                VALUES (%s, %s, 'paid', %s, %s)
                ON CONFLICT (idempotency_key) DO NOTHING
                RETURNING order_id
                """,
                (user_id, address_id, total_amount, idem_key),
            ).fetchone()
            if inserted is None:
                existing_row = conn.execute(
                    "SELECT order_id FROM orders WHERE idempotency_key = %s",
                    (idem_key,),
                ).fetchone()
                assert existing_row is not None
                bundle = self._fetch_order_bundle(conn, existing_row["order_id"])
                assert bundle is not None
                self.metrics.record_idempotent_replay()
                return {**bundle, "idempotent_replay": True}

            order_id = inserted["order_id"]

            # 5. Decrement inventory & write order_details
            for pid in ordered_pids:
                prod = by_pid[pid]
                req_qty = merged[pid]["quantity"]
                discount = merged[pid]["discount"]
                updated = conn.execute(
                    """
                    UPDATE inventory
                    SET quantity = quantity - %s, last_updated = now()
                    WHERE product_id = %s AND quantity >= %s
                    RETURNING quantity
                    """,
                    (req_qty, pid, req_qty),
                ).fetchone()
                if updated is None:
                    raise InsufficientStockError(f"Concurrent stock depletion for product {pid}")

                conn.execute(
                    """
                    INSERT INTO order_details (order_id, product_id, quantity, unit_price, discount)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (order_id, pid, req_qty, prod["price"], discount),
                )

            # 6. Insert idempotent payment
            conn.execute(
                """
                INSERT INTO payments (order_id, amount, payment_method, status, idempotency_key)
                VALUES (%s, %s, %s, 'completed', %s)
                ON CONFLICT (idempotency_key) DO NOTHING
                """,
                (order_id, total_amount, payment_method, pay_idem_key),
            )

            # 7. Create one shipment per seller in this order
            for sid in sorted(sellers_in_order, key=str):
                conn.execute(
                    """
                    INSERT INTO shipments (order_id, seller_id, status)
                    VALUES (%s, %s, 'preparing')
                    """,
                    (order_id, sid),
                )

            # 8. Mark cart converted if checked out from cart
            if cart_id is not None:
                conn.execute(
                    "UPDATE carts SET status = 'converted' WHERE cart_id = %s",
                    (cart_id,),
                )

            bundle = self._fetch_order_bundle(conn, order_id)
            assert bundle is not None
            return {**bundle, "idempotent_replay": False}

        try:
            return self._tx(_op, after_commit_hook=after_commit_hook)
        except psycopg.errors.ForeignKeyViolation as exc:
            raise NotFoundError("User or Address not found") from exc
        except psycopg.errors.UniqueViolation as exc:
            if is_idempotency_conflict(exc):
                def _lookup(conn: psycopg.Connection) -> dict[str, Any]:
                    row = conn.execute(
                        "SELECT order_id FROM orders WHERE idempotency_key = %s",
                        (idem_key,),
                    ).fetchone()
                    assert row is not None
                    bundle = self._fetch_order_bundle(conn, row["order_id"])
                    assert bundle is not None
                    self.metrics.record_idempotent_replay()
                    return {**bundle, "idempotent_replay": True}

                return self._tx(_lookup)
            raise

    def get_order(self, order_id: UUID) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            bundle = self._fetch_order_bundle(conn, order_id)
            if bundle is None:
                raise NotFoundError(f"Order {order_id} not found")
            return bundle

        return self._tx(_op)

    def list_user_orders(self, user_id: UUID) -> list[dict[str, Any]]:
        def _op(conn: psycopg.Connection) -> list[dict[str, Any]]:
            return conn.execute(
                """
                SELECT order_id, user_id, address_id, order_date, status, total_amount, idempotency_key
                FROM orders
                WHERE user_id = %s
                ORDER BY order_date DESC
                """,
                (user_id,),
            ).fetchall()

        return self._tx(_op)

    def cancel_order(self, order_id: UUID) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            order = conn.execute(
                "SELECT order_id, status FROM orders WHERE order_id = %s FOR UPDATE",
                (order_id,),
            ).fetchone()
            if order is None:
                raise NotFoundError(f"Order {order_id} not found")
            if order["status"] == "cancelled":
                bundle = self._fetch_order_bundle(conn, order_id)
                assert bundle is not None
                return bundle
            if order["status"] in ("shipped", "delivered"):
                raise ConflictError(f"Cannot cancel order in '{order['status']}' state")

            lines = conn.execute(
                "SELECT product_id, quantity FROM order_details WHERE order_id = %s ORDER BY product_id",
                (order_id,),
            ).fetchall()
            for line in lines:
                conn.execute(
                    """
                    UPDATE inventory
                    SET quantity = quantity + %s, last_updated = now()
                    WHERE product_id = %s
                    """,
                    (line["quantity"], line["product_id"]),
                )

            conn.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = %s", (order_id,))
            conn.execute("UPDATE payments SET status = 'refunded' WHERE order_id = %s", (order_id,))
            bundle = self._fetch_order_bundle(conn, order_id)
            assert bundle is not None
            return bundle

        return self._tx(_op)

    def update_shipment(
        self,
        shipment_id: UUID,
        *,
        status: str,
        tracking_number: str | None = None,
        carrier: str | None = None,
    ) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            row = conn.execute(
                """
                UPDATE shipments
                SET status          = %s,
                    tracking_number = COALESCE(%s, tracking_number),
                    carrier         = COALESCE(%s, carrier),
                    shipment_date   = CASE WHEN %s = 'in_transit' AND shipment_date IS NULL THEN now() ELSE shipment_date END,
                    delivery_date   = CASE WHEN %s = 'delivered' AND delivery_date IS NULL THEN now() ELSE delivery_date END
                WHERE shipment_id = %s
                RETURNING shipment_id, order_id, seller_id, tracking_number, carrier, status, shipment_date, delivery_date
                """,
                (status, tracking_number, carrier, status, status, shipment_id),
            ).fetchone()
            if row is None:
                raise NotFoundError(f"Shipment {shipment_id} not found")
            return row

        return self._tx(_op)

    # ------------------------------------------------------------------
    # Cluster Diagnostics
    # ------------------------------------------------------------------
    def get_cluster_info(self) -> dict[str, Any]:
        def _op(conn: psycopg.Connection) -> dict[str, Any]:
            node_row = conn.execute("SELECT crdb_internal.node_id() AS node_id").fetchone()
            nodes = conn.execute(
                """
                SELECT node_id, address, is_live
                FROM crdb_internal.gossip_nodes
                ORDER BY node_id
                """
            ).fetchall()
            counts = conn.execute(
                """
                SELECT
                    (SELECT count(*) FROM users) AS users,
                    (SELECT count(*) FROM sellers) AS sellers,
                    (SELECT count(*) FROM categories) AS categories,
                    (SELECT count(*) FROM products) AS products,
                    (SELECT count(*) FROM orders) AS orders,
                    (SELECT count(*) FROM payments) AS payments
                """
            ).fetchone()
            return {
                "connected_node_id": int(node_row["node_id"]) if node_row else None,
                "gossip_nodes": nodes,
                "table_counts": counts,
                "resilience_metrics": self.metrics.snapshot(),
                "pool_stats": self.manager.get_stats(),
            }

        return self._tx(_op)
