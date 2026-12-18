import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Enum,
    ForeignKey,
    Identity,
    Index,
    MetaData,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s",
            "pk": "pk_%(table_name)s",
        }
    )


class OrderStatus(enum.StrEnum):
    NEW = "new"
    COOKING = "cooking"
    DELIVERING = "delivering"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


class CourierStatus(enum.StrEnum):
    FREE = "free"
    BUSY = "busy"
    OFFLINE = "offline"


class PaymentMethod(enum.StrEnum):
    CARD = "card"
    CASH = "cash"


class PaymentStatus(enum.StrEnum):
    PENDING = "pending"
    PAID = "paid"
    REFUNDED = "refunded"
    CANCELLED = "cancelled"


def pg_enum(enum_class, name):
    return Enum(enum_class, name=name, values_callable=lambda items: [i.value for i in items])


order_status_type = pg_enum(OrderStatus, "order_status")


class Customer(Base):
    __tablename__ = "customer"
    __table_args__ = (
        CheckConstraint(r"phone ~ '^\+380[0-9]{9}$'", name="phone_format"),
        Index(
            "uq_customer_active_phone",
            "phone",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    customer_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(13))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    deleted_at: Mapped[datetime | None]

    addresses: Mapped[list["Address"]] = relationship(
        back_populates="customer", order_by="Address.address_id"
    )


class Address(Base):
    __tablename__ = "address"
    __table_args__ = (Index("ix_address_customer_id", "customer_id"),)

    address_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.customer_id", ondelete="CASCADE"))
    street: Mapped[str] = mapped_column(String(100))
    building: Mapped[str] = mapped_column(String(10))
    apartment: Mapped[str | None] = mapped_column(String(10))

    customer: Mapped[Customer] = relationship(back_populates="addresses")


class Restaurant(Base):
    __tablename__ = "restaurant"
    __table_args__ = (
        CheckConstraint("min_order_amount >= 0", name="min_order_amount"),
        CheckConstraint("delivery_fee >= 0", name="delivery_fee"),
    )

    restaurant_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    min_order_amount: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))


class Category(Base):
    __tablename__ = "category"

    category_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)


class Dish(Base):
    __tablename__ = "dish"
    __table_args__ = (
        CheckConstraint("price > 0", name="price"),
        CheckConstraint("portions_left >= 0", name="portions_left"),
        UniqueConstraint("restaurant_id", "name"),
        Index("ix_dish_category_id", "category_id"),
    )

    dish_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurant.restaurant_id"))
    category_id: Mapped[int] = mapped_column(ForeignKey("category.category_id"))
    name: Mapped[str] = mapped_column(String(100))
    price: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    portions_left: Mapped[int]
    version: Mapped[int] = mapped_column(server_default=text("1"))

    restaurant: Mapped[Restaurant] = relationship()
    category: Mapped[Category] = relationship()


class Courier(Base):
    __tablename__ = "courier"
    __table_args__ = (CheckConstraint(r"phone ~ '^\+380[0-9]{9}$'", name="phone_format"),)

    courier_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str] = mapped_column(String(13), unique=True)
    status: Mapped[CourierStatus] = mapped_column(
        pg_enum(CourierStatus, "courier_status"), server_default="free"
    )


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("delivery_fee >= 0", name="delivery_fee"),
        CheckConstraint(
            "status NOT IN ('delivering', 'delivered') OR courier_id IS NOT NULL",
            name="courier_required",
        ),
        Index("ix_orders_customer_id_created_at", "customer_id", "created_at"),
        Index("ix_orders_restaurant_id_created_at", "restaurant_id", "created_at"),
        Index(
            "uq_orders_courier_delivering",
            "courier_id",
            unique=True,
            postgresql_where=text("status = 'delivering'"),
        ),
    )

    order_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customer.customer_id"))
    restaurant_id: Mapped[int] = mapped_column(ForeignKey("restaurant.restaurant_id"))
    courier_id: Mapped[int | None] = mapped_column(ForeignKey("courier.courier_id"))
    delivery_address: Mapped[str] = mapped_column(String(200))
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    status: Mapped[OrderStatus] = mapped_column(order_status_type, server_default="new")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    restaurant: Mapped[Restaurant] = relationship()
    items: Mapped[list["OrderItem"]] = relationship(order_by="OrderItem.dish_id")
    payment: Mapped["Payment"] = relationship()
    history: Mapped[list["OrderStatusHistory"]] = relationship(
        order_by="OrderStatusHistory.history_id"
    )


class OrderItem(Base):
    __tablename__ = "order_item"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="quantity"),
        CheckConstraint("unit_price > 0", name="unit_price"),
        Index("ix_order_item_dish_id", "dish_id"),
    )

    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), primary_key=True
    )
    dish_id: Mapped[int] = mapped_column(ForeignKey("dish.dish_id"), primary_key=True)
    quantity: Mapped[int] = mapped_column(SmallInteger)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(8, 2))

    dish: Mapped[Dish] = relationship()


class Payment(Base):
    __tablename__ = "payment"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount"),
        CheckConstraint("(status IN ('paid', 'refunded')) = (paid_at IS NOT NULL)", name="paid_at"),
    )

    payment_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.order_id", ondelete="CASCADE"), unique=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(8, 2))
    method: Mapped[PaymentMethod] = mapped_column(pg_enum(PaymentMethod, "payment_method"))
    status: Mapped[PaymentStatus] = mapped_column(pg_enum(PaymentStatus, "payment_status"))
    paid_at: Mapped[datetime | None]


class OrderStatusHistory(Base):
    __tablename__ = "order_status_history"
    __table_args__ = (Index("ix_order_status_history_order_id", "order_id"),)

    history_id: Mapped[int] = mapped_column(Identity(always=True), primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.order_id", ondelete="CASCADE"))
    status: Mapped[OrderStatus] = mapped_column(order_status_type)
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
