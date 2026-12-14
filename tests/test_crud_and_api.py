"""End-to-end CRUD and REST API tests (Person 3 verification)."""

from __future__ import annotations

import uuid
from decimal import Decimal


def _uid() -> str:
    return uuid.uuid4().hex[:8]


def test_health_and_cluster_status(api_client):
    res = api_client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["node_id"] in (1, 2, 3, 4)

    status_res = api_client.get("/cluster/status")
    assert status_res.status_code == 200
    cluster = status_res.json()
    live_nodes = [n for n in cluster["gossip_nodes"] if n["is_live"]]
    assert len(live_nodes) >= 3


def test_full_store_crud_and_checkout_lifecycle(api_client):
    tag = _uid()

    # 1. Create seller user & buyer user
    seller_user = api_client.post(
        "/users",
        json={
            "first_name": "Seller",
            "last_name": "One",
            "email": f"seller_{tag}@test.local",
            "password": "secret123",
            "role": "seller",
        },
    )
    assert seller_user.status_code == 201, seller_user.text
    seller_uid = seller_user.json()["user_id"]

    buyer_user = api_client.post(
        "/users",
        json={
            "first_name": "Buyer",
            "last_name": "One",
            "email": f"buyer_{tag}@test.local",
            "password": "secret123",
            "role": "customer",
        },
    )
    assert buyer_user.status_code == 201, buyer_user.text
    buyer_uid = buyer_user.json()["user_id"]

    # Update & read user
    upd = api_client.put(f"/users/{buyer_uid}", json={"first_name": "BuyerUpdated"})
    assert upd.status_code == 200
    assert upd.json()["first_name"] == "BuyerUpdated"
    assert api_client.get(f"/users/{buyer_uid}").status_code == 200

    # 2. Address
    addr = api_client.post(
        f"/users/{buyer_uid}/addresses",
        json={"city": "Cairo", "street": "10 Nile St", "postal_code": "11511", "country": "Egypt"},
    )
    assert addr.status_code == 201
    addr_id = addr.json()["address_id"]

    # 3. Seller & Category
    seller = api_client.post(
        "/sellers",
        json={
            "user_id": seller_uid,
            "store_name": f"Store {tag}",
            "business_email": f"biz_{tag}@test.local",
            "status": "active",
        },
    )
    assert seller.status_code == 201
    seller_id = seller.json()["seller_id"]

    cat = api_client.post(
        "/categories",
        json={"category_name": f"Cat_{tag}", "description": "Test category"},
    )
    assert cat.status_code == 201
    cat_id = cat.json()["category_id"]

    # 4. Product + initial inventory + restock
    prod = api_client.post(
        "/products",
        json={
            "seller_id": seller_id,
            "category_id": cat_id,
            "product_name": f"Widget_{tag}",
            "price": "100.00",
            "brand": "TestBrand",
            "initial_quantity": 10,
        },
    )
    assert prod.status_code == 201
    prod_id = prod.json()["product_id"]
    assert prod.json()["quantity"] == 10

    restock = api_client.post(f"/products/{prod_id}/restock", json={"delta": 5})
    assert restock.status_code == 200
    assert restock.json()["quantity"] == 15

    # 5. Wishlist & Cart
    wl = api_client.post(f"/users/{buyer_uid}/wishlist/items", json={"product_id": prod_id})
    assert wl.status_code == 200
    assert len(api_client.get(f"/users/{buyer_uid}/wishlist").json()["items"]) == 1

    c1 = api_client.post(f"/users/{buyer_uid}/cart/items", json={"product_id": prod_id, "quantity": 2})
    assert c1.status_code == 200
    # Upsert updates quantity in the single active cart
    c2 = api_client.post(f"/users/{buyer_uid}/cart/items", json={"product_id": prod_id, "quantity": 3})
    assert c2.status_code == 200
    cart_data = api_client.get(f"/users/{buyer_uid}/cart").json()
    assert len(cart_data["items"]) == 1
    assert cart_data["items"][0]["quantity"] == 3

    # 6. Checkout from cart with explicit Idempotency-Key header
    idem_key = str(uuid.uuid4())
    order_res = api_client.post(
        "/orders",
        headers={"Idempotency-Key": idem_key},
        json={"user_id": buyer_uid, "address_id": addr_id, "from_cart": True, "payment_method": "card"},
    )
    assert order_res.status_code == 201, order_res.text
    order = order_res.json()
    assert order["idempotent_replay"] is False
    assert Decimal(str(order["total_amount"])) == Decimal("300.00")
    assert order["status"] == "paid"
    assert len(order["payments"]) == 1
    assert len(order["shipments"]) == 1

    # Stock dropped from 15 to 12
    assert api_client.get(f"/products/{prod_id}").json()["quantity"] == 12

    # 7. Shipment status transition
    ship_id = order["shipments"][0]["shipment_id"]
    ship_res = api_client.patch(
        f"/shipments/{ship_id}",
        json={"status": "in_transit", "tracking_number": f"TRK-{tag}", "carrier": "DHL"},
    )
    assert ship_res.status_code == 200
    assert ship_res.json()["status"] == "in_transit"

    # 8. Cancel order -> restores inventory back to 15 and marks payment refunded
    cancel_res = api_client.post(f"/orders/{order['order_id']}/cancel")
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"
    assert cancel_res.json()["payments"][0]["status"] == "refunded"
    assert api_client.get(f"/products/{prod_id}").json()["quantity"] == 15
