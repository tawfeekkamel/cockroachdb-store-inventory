"""Idempotent seed data loader for the Commercial Store Inventory System."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from app.repository import ConflictError, StoreRepository

SAMPLE_USERS = [
    ("Admin", "Store", "admin@store.local", "admin1234", "admin"),
    ("Omar", "Hassan", "seller1@store.local", "seller1234", "seller"),
    ("Sara", "Ali", "seller2@store.local", "seller1234", "seller"),
    ("Youssef", "Mahmoud", "buyer1@store.local", "buyer1234", "customer"),
    ("Nour", "Ibrahim", "buyer2@store.local", "buyer1234", "customer"),
]

SAMPLE_CATEGORIES = [
    ("Electronics", "Laptops, audio gear, and smart accessories"),
    ("Books", "Distributed systems, algorithms, and software engineering"),
    ("Home & Kitchen", "Smart home appliances and daily essentials"),
    ("Accessories", "Cables, hubs, bags, and desk peripherals"),
]


def seed_database(repo: StoreRepository) -> dict[str, Any]:
    """Populate sample users, sellers, categories, addresses, and 12 products idempotently."""
    users_by_email: dict[str, dict[str, Any]] = {}
    for first, last, email, pw, role in SAMPLE_USERS:
        existing = repo.get_user_by_email(email)
        if existing is None:
            existing = repo.create_user(
                first_name=first, last_name=last, email=email, password=pw, role=role
            )
        users_by_email[email] = existing

    # Ensure addresses for buyers
    addresses_by_email: dict[str, dict[str, Any]] = {}
    for email, city, street, postal in [
        ("buyer1@store.local", "Cairo", "14 Tahrir St, Dokki", "12311"),
        ("buyer2@store.local", "Alexandria", "22 Corniche Rd, Stanley", "21500"),
    ]:
        uid = users_by_email[email]["user_id"]
        addrs = repo.list_user_addresses(uid)
        if not addrs:
            addrs = [repo.create_address(uid, city=city, street=street, country="Egypt", postal_code=postal)]
        addresses_by_email[email] = addrs[0]

    # Ensure sellers
    existing_sellers = {s["business_email"]: s for s in repo.list_sellers()}
    sellers_by_email: dict[str, dict[str, Any]] = {}
    for user_email, store_name, biz_email in [
        ("seller1@store.local", "Cairo Tech Hub", "contact@cairotech.local"),
        ("seller2@store.local", "Alexandria Press & Home", "orders@alexpress.local"),
    ]:
        if biz_email in existing_sellers:
            sellers_by_email[biz_email] = existing_sellers[biz_email]
        else:
            try:
                sellers_by_email[biz_email] = repo.create_seller(
                    user_id=users_by_email[user_email]["user_id"],
                    store_name=store_name,
                    business_email=biz_email,
                    status="active",
                )
            except ConflictError:
                sellers_by_email = {s["business_email"]: s for s in repo.list_sellers()}

    # Ensure categories
    cats_by_name = {c["category_name"]: c for c in repo.list_categories()}
    for cname, desc in SAMPLE_CATEGORIES:
        if cname not in cats_by_name:
            cats_by_name[cname] = repo.create_category(category_name=cname, description=desc)

    # Ensure 12 products
    existing_products = {p["product_name"]: p for p in repo.list_products(active_only=False, limit=200)}
    catalog = [
        ("Noise-Cancelling Headphones", "Electronics", "contact@cairotech.local", "349.99", "SoundCore", 45),
        ("Mechanical Keyboard 75%", "Electronics", "contact@cairotech.local", "129.50", "KeyChron", 60),
        ("27-inch 4K IPS Monitor", "Electronics", "contact@cairotech.local", "499.00", "Dell", 25),
        ("USB-C NVMe SSD 1TB", "Electronics", "contact@cairotech.local", "109.00", "Samsung", 80),
        ("Designing Data-Intensive Apps", "Books", "orders@alexpress.local", "48.00", "O'Reilly", 100),
        ("CockroachDB: The Definitive Guide", "Books", "orders@alexpress.local", "54.00", "O'Reilly", 70),
        ("Database Internals", "Books", "orders@alexpress.local", "52.00", "O'Reilly", 65),
        ("Espresso Barista Machine", "Home & Kitchen", "orders@alexpress.local", "289.00", "Breville", 20),
        ("Smart Air Purifier", "Home & Kitchen", "orders@alexpress.local", "179.00", "Philips", 35),
        ("GaN 100W Multi-Port Charger", "Accessories", "contact@cairotech.local", "59.99", "Anker", 120),
        ("Thunderbolt 4 Dock", "Accessories", "contact@cairotech.local", "199.00", "CalDigit", 30),
        ("Ergonomic Aluminum Laptop Stand", "Accessories", "orders@alexpress.local", "39.50", "RainDesign", 90),
    ]
    created_count = 0
    for pname, cname, biz_email, price, brand, qty in catalog:
        if pname not in existing_products:
            repo.create_product(
                seller_id=sellers_by_email[biz_email]["seller_id"],
                category_id=cats_by_name[cname]["category_id"],
                product_name=pname,
                price=Decimal(price),
                brand=brand,
                initial_quantity=qty,
                description=f"{brand} {pname}",
            )
            created_count += 1

    return {
        "users": len(users_by_email),
        "sellers": len(sellers_by_email),
        "categories": len(cats_by_name),
        "products_created": created_count,
        "total_products": len(repo.list_products(active_only=False, limit=200)),
        "buyer1_id": str(users_by_email["buyer1@store.local"]["user_id"]),
        "buyer1_address_id": str(addresses_by_email["buyer1@store.local"]["address_id"]),
    }
