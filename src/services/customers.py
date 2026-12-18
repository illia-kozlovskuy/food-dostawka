from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.errors import ConflictError, NotFoundError
from src.models import Address, Customer
from src.repositories import customers
from src.services.validators import validate_phone, validate_text


def register_customer(
    session: Session,
    full_name: str,
    phone: str,
    street: str,
    building: str,
    apartment: str | None = None,
) -> Customer:
    validate_text(full_name, "ім'я")
    validate_text(street, "вулиця")
    validate_text(building, "будинок")
    validate_phone(phone)

    try:
        with session.begin():
            customer = Customer(full_name=full_name, phone=phone)
            customer.addresses.append(
                Address(street=street, building=building, apartment=apartment)
            )
            session.add(customer)
    except IntegrityError as error:
        raise ConflictError("Клієнт із таким телефоном уже існує") from error
    return customer


def get_customer(session: Session, customer_id: int) -> Customer:
    customer = customers.get_active(session, customer_id)
    if customer is None:
        raise NotFoundError("Клієнта не знайдено")
    return customer


def deactivate_customer(session: Session, customer_id: int) -> None:
    with session.begin():
        customer = customers.lock_active(session, customer_id)
        if customer is None:
            raise NotFoundError("Клієнта не знайдено")
        if customers.has_unfinished_orders(session, customer_id):
            raise ConflictError("У клієнта є незавершені замовлення")
        customer.deleted_at = func.now()
