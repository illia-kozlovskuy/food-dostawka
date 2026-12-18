from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict

from src.models import OrderStatus, PaymentMethod, PaymentStatus


class FromModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CustomerIn(BaseModel):
    full_name: str
    phone: str
    street: str
    building: str
    apartment: str | None = None


class AddressOut(FromModel):
    address_id: int
    street: str
    building: str
    apartment: str | None


class CustomerOut(FromModel):
    customer_id: int
    full_name: str
    phone: str
    addresses: list[AddressOut]


class OrderIn(BaseModel):
    customer_id: int
    address_id: int
    restaurant_id: int
    items: dict[int, int]
    payment_method: PaymentMethod


class StatusIn(BaseModel):
    status: OrderStatus


class CourierIn(BaseModel):
    courier_id: int


class PriceIn(BaseModel):
    price: Decimal
    version: int


class DishOut(FromModel):
    dish_id: int
    name: str
    price: Decimal
    portions_left: int
    version: int


class RestaurantOut(FromModel):
    restaurant_id: int
    name: str


class DishShort(FromModel):
    name: str


class ItemOut(FromModel):
    dish_id: int
    dish: DishShort
    quantity: int
    unit_price: Decimal


class PaymentOut(FromModel):
    amount: Decimal
    method: PaymentMethod
    status: PaymentStatus


class HistoryOut(FromModel):
    status: OrderStatus
    changed_at: datetime


class OrderOut(FromModel):
    order_id: int
    customer_id: int
    courier_id: int | None
    restaurant: RestaurantOut
    delivery_address: str
    delivery_fee: Decimal
    status: OrderStatus
    created_at: datetime
    items: list[ItemOut]
    payment: PaymentOut
    history: list[HistoryOut]
