import pytest
from sqlalchemy import func, select

from src.errors import ConflictError, NotFoundError, ValidationError
from src.models import Address, Customer, OrderStatus
from src.services import customers, orders
from test.helpers import make_order

PHONE = "+380000000009"


def test_register_creates_customer_with_address(session, data):
    created = customers.register_customer(session, "Іван Франко", PHONE, "Садова", "7", "2")
    saved = customers.get_customer(session, created.customer_id)
    assert saved.full_name == "Іван Франко"
    assert [a.street for a in saved.addresses] == ["Садова"]


def test_duplicate_phone_rolls_back_everything(session, new_session, data):
    with pytest.raises(ConflictError):
        customers.register_customer(session, "Інша людина", "+380000000001", "Садова", "7")
    with new_session() as check:
        assert check.scalar(select(func.count()).select_from(Customer)) == 1
        assert check.scalar(select(func.count()).select_from(Address)) == 1


def test_register_rejects_bad_phone(session):
    with pytest.raises(ValidationError):
        customers.register_customer(session, "Іван", "123", "Садова", "7")


def test_deactivate_keeps_row_but_hides_customer(session, new_session, data):
    customers.deactivate_customer(session, data.customer_id)
    with new_session() as check:
        assert check.get(Customer, data.customer_id).deleted_at is not None
        with pytest.raises(NotFoundError):
            customers.get_customer(check, data.customer_id)


def test_deactivate_rejected_with_unfinished_order(session, data):
    order_id = make_order(session, data).order_id
    with pytest.raises(ConflictError):
        customers.deactivate_customer(session, data.customer_id)
    orders.change_status(session, order_id, OrderStatus.CANCELLED)
    customers.deactivate_customer(session, data.customer_id)


def test_deactivate_unknown_customer(session, data):
    with pytest.raises(NotFoundError):
        customers.deactivate_customer(session, 999)


def test_phone_can_be_reused_after_deactivation(session, new_session, data):
    customers.deactivate_customer(session, data.customer_id)
    with new_session() as other:
        created = customers.register_customer(other, "Нова Олена", "+380000000001", "Нова", "1")
    assert created.customer_id != data.customer_id


def test_deactivated_customer_cannot_order(session, new_session, data):
    customers.deactivate_customer(session, data.customer_id)
    with new_session() as other, pytest.raises(NotFoundError):
        make_order(other, data)
