"""Pydantic v2 request and response models for the Commercial Store API."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=50)
    last_name: str = Field(..., min_length=1, max_length=50)
    email: str = Field(..., min_length=3, max_length=100)
    password: str = Field(..., min_length=4, max_length=128)
    role: Literal["customer", "seller", "admin"] = "customer"


class UserUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=50)
    last_name: str | None = Field(default=None, min_length=1, max_length=50)
    role: Literal["customer", "seller", "admin"] | None = None


class AddressCreate(BaseModel):
    city: str = Field(..., min_length=1, max_length=50)
    street: str = Field(..., min_length=1, max_length=100)
    postal_code: str | None = Field(default=None, max_length=15)
    country: str = Field(..., min_length=1, max_length=50)


class SellerCreate(BaseModel):
    user_id: UUID
    store_name: str = Field(..., min_length=1, max_length=100)
    business_email: str = Field(..., min_length=3, max_length=100)
    status: Literal["pending", "active", "suspended"] = "active"


class SellerStatusUpdate(BaseModel):
    status: Literal["pending", "active", "suspended"]


class CategoryCreate(BaseModel):
    category_name: str = Field(..., min_length=1, max_length=50)
    description: str | None = None


class ProductCreate(BaseModel):
    seller_id: UUID
    category_id: UUID
    product_name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    price: Decimal = Field(..., ge=0)
    brand: str | None = Field(default=None, max_length=50)
    initial_quantity: int = Field(default=0, ge=0)
    is_active: bool = True


class ProductUpdate(BaseModel):
    product_name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    price: Decimal | None = Field(default=None, ge=0)
    brand: str | None = Field(default=None, max_length=50)
    is_active: bool | None = None


class RestockRequest(BaseModel):
    delta: int = Field(..., description="Quantity to add (must be non-zero)")


class CartItemUpsert(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)


class WishlistItemAdd(BaseModel):
    product_id: UUID


class OrderLineInput(BaseModel):
    product_id: UUID
    quantity: int = Field(..., gt=0)
    discount: Decimal = Field(default=Decimal("0.00"), ge=0)


class OrderPlaceRequest(BaseModel):
    user_id: UUID
    address_id: UUID
    payment_method: str = Field(default="card", min_length=1, max_length=20)
    from_cart: bool = False
    items: list[OrderLineInput] = Field(default_factory=list)
    idempotency_key: UUID | None = None


class ShipmentUpdate(BaseModel):
    status: Literal["preparing", "in_transit", "delivered", "returned"]
    tracking_number: str | None = Field(default=None, max_length=50)
    carrier: str | None = Field(default=None, max_length=30)


class HealthResponse(BaseModel):
    status: str
    node_id: int
    timestamp: datetime
