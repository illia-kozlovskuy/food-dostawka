from sqlalchemy import exists, select
from sqlalchemy.orm import Session, selectinload

from src.models import Address, Customer, Order, OrderStatus

FINAL_STATUSES = (OrderStatus.DELIVERED, OrderStatus.CANCELLED)


def get_active(session: Session, customer_id: int) -> Customer | None:
    return session.scalar(
        select(Customer)
        .options(selectinload(Customer.addresses))
        .where(Customer.customer_id == customer_id, Customer.deleted_at.is_(None))
    )


def lock_active(session: Session, customer_id: int, shared: bool = False) -> Customer | None:
    return session.scalar(
        select(Customer)
        .where(Customer.customer_id == customer_id, Customer.deleted_at.is_(None))
        .with_for_update(read=shared)
    )


def get_address(session: Session, customer_id: int, address_id: int) -> Address | None:
    return session.scalar(
        select(Address).where(Address.address_id == address_id, Address.customer_id == customer_id)
    )


def has_unfinished_orders(session: Session, customer_id: int) -> bool:
    return session.scalar(
        select(
            exists().where(Order.customer_id == customer_id, Order.status.not_in(FINAL_STATUSES))
        )
    )
