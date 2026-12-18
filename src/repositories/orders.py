from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from src.models import Courier, Order, OrderItem, OrderStatus, Payment, Restaurant


def get(session: Session, order_id: int) -> Order | None:
    return session.scalar(
        select(Order)
        .options(
            selectinload(Order.restaurant),
            selectinload(Order.items).selectinload(OrderItem.dish),
            selectinload(Order.payment),
            selectinload(Order.history),
        )
        .where(Order.order_id == order_id)
        .execution_options(populate_existing=True)
    )


def lock(session: Session, order_id: int) -> Order | None:
    return session.scalar(select(Order).where(Order.order_id == order_id).with_for_update())


def lock_courier(session: Session, courier_id: int) -> Courier | None:
    return session.scalar(select(Courier).where(Courier.courier_id == courier_id).with_for_update())


def remove(session: Session, order_id: int) -> None:
    session.execute(delete(Order).where(Order.order_id == order_id))


def find_by_customer(
    session: Session,
    customer_id: int,
    status: OrderStatus | None = None,
    limit: int = 20,
    offset: int = 0,
):
    query = (
        select(
            Order.order_id,
            Restaurant.name.label("restaurant"),
            Order.status,
            Payment.amount,
            Order.created_at,
        )
        .join(Restaurant, Restaurant.restaurant_id == Order.restaurant_id)
        .join(Payment, Payment.order_id == Order.order_id)
        .where(Order.customer_id == customer_id)
    )
    if status is not None:
        query = query.where(Order.status == status)
    query = query.order_by(Order.created_at.desc(), Order.order_id.desc())
    return session.execute(query.limit(limit).offset(offset)).mappings().all()
