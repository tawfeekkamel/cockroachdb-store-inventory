"""FastAPI REST API for the Commercial Store Inventory System on CockroachDB."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import UUID

from fastapi import FastAPI, Header, HTTPException, Query, Response, status

from app.db.pool import FailoverConnectionManager
from app.db.resilience import TransactionMetrics
from app.models import (
    AddressCreate,
    CartItemUpsert,
    CategoryCreate,
    OrderPlaceRequest,
    ProductCreate,
    ProductUpdate,
    RestockRequest,
    SellerCreate,
    SellerStatusUpdate,
    ShipmentUpdate,
    UserCreate,
    UserUpdate,
    WishlistItemAdd,
)
from app.repository import (
    ConflictError,
    EmptyCartError,
    InsufficientStockError,
    NotFoundError,
    StoreRepository,
)

manager = FailoverConnectionManager()
metrics = TransactionMetrics()
repo = StoreRepository(manager, metrics)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    manager.open()
    try:
        yield
    finally:
        manager.close()


app = FastAPI(
    title="Commercial Store Inventory System",
    description="Distributed Database Systems (CockroachDB v23.1 + Psycopg 3) Backend API",
    version="1.0.0",
    lifespan=lifespan,
)


def _handle_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, NotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, (ConflictError, InsufficientStockError)):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, (EmptyCartError, ValueError)):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@app.get("/health")
def health():
    node_id = manager.get_node_id()
    return {
        "status": "ok",
        "node_id": node_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.get("/cluster/status")
def cluster_status():
    return repo.get_cluster_info()


@app.get("/metrics")
def get_metrics():
    return {
        "transactions": metrics.snapshot(),
        "pool": manager.get_stats(),
    }


# --- Users & Addresses ---
@app.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate):
    try:
        return repo.create_user(**payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.get("/users")
def list_users(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0)):
    return repo.list_users(limit=limit, offset=offset)


@app.get("/users/{user_id}")
def get_user(user_id: UUID):
    try:
        return repo.get_user(user_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.put("/users/{user_id}")
def update_user(user_id: UUID, payload: UserUpdate):
    try:
        return repo.update_user(user_id, **payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: UUID):
    try:
        repo.delete_user(user_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.post("/users/{user_id}/addresses", status_code=status.HTTP_201_CREATED)
def create_address(user_id: UUID, payload: AddressCreate):
    try:
        return repo.create_address(user_id, **payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.get("/users/{user_id}/addresses")
def list_addresses(user_id: UUID):
    return repo.list_user_addresses(user_id)


# --- Sellers & Categories ---
@app.post("/sellers", status_code=status.HTTP_201_CREATED)
def create_seller(payload: SellerCreate):
    try:
        return repo.create_seller(**payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.get("/sellers")
def list_sellers():
    return repo.list_sellers()


@app.patch("/sellers/{seller_id}/status")
def update_seller_status(seller_id: UUID, payload: SellerStatusUpdate):
    try:
        return repo.update_seller_status(seller_id, payload.status)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(payload: CategoryCreate):
    try:
        return repo.create_category(**payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.get("/categories")
def list_categories():
    return repo.list_categories()


# --- Products & Inventory ---
@app.post("/products", status_code=status.HTTP_201_CREATED)
def create_product(payload: ProductCreate):
    try:
        return repo.create_product(**payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.get("/products")
def list_products(
    category_id: UUID | None = None,
    seller_id: UUID | None = None,
    active_only: bool = True,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    return repo.list_products(
        category_id=category_id,
        seller_id=seller_id,
        active_only=active_only,
        limit=limit,
        offset=offset,
    )


@app.get("/products/{product_id}")
def get_product(product_id: UUID):
    try:
        return repo.get_product(product_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.put("/products/{product_id}")
def update_product(product_id: UUID, payload: ProductUpdate):
    try:
        return repo.update_product(product_id, **payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.post("/products/{product_id}/restock")
def restock_product(product_id: UUID, payload: RestockRequest):
    try:
        return repo.restock_inventory(product_id, payload.delta)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.delete("/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: UUID):
    try:
        repo.delete_product(product_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    except Exception as exc:
        raise _handle_domain_error(exc)


# --- Carts & Wishlists ---
@app.get("/users/{user_id}/cart")
def get_cart(user_id: UUID):
    return repo.get_cart_details(user_id)


@app.post("/users/{user_id}/cart/items")
def upsert_cart_item(user_id: UUID, payload: CartItemUpsert):
    try:
        return repo.upsert_cart_item(user_id, payload.product_id, payload.quantity)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.delete("/users/{user_id}/cart/items/{product_id}")
def remove_cart_item(user_id: UUID, product_id: UUID):
    removed = repo.remove_cart_item(user_id, product_id)
    return {"removed": removed}


@app.get("/users/{user_id}/wishlist")
def get_wishlist(user_id: UUID):
    return repo.get_wishlist_details(user_id)


@app.post("/users/{user_id}/wishlist/items")
def add_wishlist_item(user_id: UUID, payload: WishlistItemAdd):
    try:
        return repo.add_wishlist_item(user_id, payload.product_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.delete("/users/{user_id}/wishlist/items/{product_id}")
def remove_wishlist_item(user_id: UUID, product_id: UUID):
    removed = repo.remove_wishlist_item(user_id, product_id)
    return {"removed": removed}


# --- Orders & Shipments ---
@app.post("/orders", status_code=status.HTTP_201_CREATED)
def place_order(
    payload: OrderPlaceRequest,
    idempotency_key_header: UUID | None = Header(default=None, alias="Idempotency-Key"),
):
    effective_key = payload.idempotency_key or idempotency_key_header
    try:
        return repo.place_order(
            user_id=payload.user_id,
            address_id=payload.address_id,
            payment_method=payload.payment_method,
            from_cart=payload.from_cart,
            items=[item.model_dump() for item in payload.items],
            idempotency_key=effective_key,
        )
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.get("/orders/{order_id}")
def get_order(order_id: UUID):
    try:
        return repo.get_order(order_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.get("/users/{user_id}/orders")
def list_user_orders(user_id: UUID):
    return repo.list_user_orders(user_id)


@app.post("/orders/{order_id}/cancel")
def cancel_order(order_id: UUID):
    try:
        return repo.cancel_order(order_id)
    except Exception as exc:
        raise _handle_domain_error(exc)


@app.patch("/shipments/{shipment_id}")
def update_shipment(shipment_id: UUID, payload: ShipmentUpdate):
    try:
        return repo.update_shipment(shipment_id, **payload.model_dump())
    except Exception as exc:
        raise _handle_domain_error(exc)
