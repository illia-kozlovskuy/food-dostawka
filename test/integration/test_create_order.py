from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from src.errors import AppError, ConflictError, NotFoundError, ValidationError
from src.models import (
    Dish,
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentMethod,
    PaymentStatus,
)
from src.services import menu, orders
from test.helpers import make_order


def count(new_session, model):
    with new_session() as check:
        return check.scalar(select(func.count()).select_from(model))


def portions(new_session, dish_id):
    with new_session() as check:
        return check.get(Dish, dish_id).portions_left


def assert_nothing_saved(new_session, data):
    assert [count(new_session, m) for m in (Order, OrderItem, Payment)] == [0, 0, 0]
    assert portions(new_session, data.pizza_id) == 5
    assert portions(new_session, data.lemonade_id) == 10


def test_create_order(session, new_session, data):
    order = make_order(session, data)
    assert order.status == OrderStatus.NEW
    assert order.delivery_address == "Хрещатик, 12, кв. 5"
    assert {i.dish.name: i.quantity for i in order.items} == {"Маргарита": 1, "Лимонад": 2}
    assert order.payment.amount == Decimal("360.00")
    assert order.payment.status == PaymentStatus.PAID
    assert [h.status for h in order.history] == [OrderStatus.NEW]
    assert portions(new_session, data.pizza_id) == 4
    assert portions(new_session, data.lemonade_id) == 8


def test_cash_order_waits_for_payment(session, data):
    order = make_order(session, data, method=PaymentMethod.CASH)
    assert order.payment.status == PaymentStatus.PENDING
    assert order.payment.paid_at is None


def test_not_enough_portions(session, new_session, data):
    with pytest.raises(ConflictError):
        make_order(session, data, {data.lemonade_id: 2, data.pizza_id: 6})
    assert_nothing_saved(new_session, data)


def test_below_minimum_amount(session, new_session, data):
    with pytest.raises(ValidationError):
        make_order(session, data, {data.lemonade_id: 1})
    assert_nothing_saved(new_session, data)


def test_dish_from_other_restaurant(session, new_session, data):
    with pytest.raises(NotFoundError):
        make_order(session, data, {data.pizza_id: 1, data.tea_id: 1})
    assert_nothing_saved(new_session, data)


@pytest.mark.parametrize("field", ["customer_id", "address_id", "restaurant_id"])
def test_unknown_reference(session, new_session, data, field):
    values = {
        "customer_id": data.customer_id,
        "address_id": data.address_id,
        "restaurant_id": data.restaurant_id,
        field: 999,
    }
    with pytest.raises(NotFoundError):
        orders.create_order(
            session, **values, items={data.pizza_id: 1}, payment_method=PaymentMethod.CARD
        )
    assert_nothing_saved(new_session, data)


def test_database_error_rolls_back(session, new_session, data, monkeypatch):
    monkeypatch.setattr(orders, "calculate_total", lambda lines: Decimal("99999999"))
    with pytest.raises(Exception, match="numeric field overflow"):
        make_order(session, data)
    assert_nothing_saved(new_session, data)


def test_price_change_does_not_affect_old_order(session, new_session, data):
    order = make_order(session, data, {data.pizza_id: 1})
    with new_session() as other:
        menu.change_price(other, data.pizza_id, Decimal("500.00"), 1)
    with new_session() as check:
        assert orders.get_order(check, order.order_id).items[0].unit_price == Decimal("200.00")


def test_concurrent_orders_do_not_oversell(new_session, data):
    def buy(_):
        with new_session() as session:
            try:
                make_order(session, data, {data.pizza_id: 2})
                return True
            except AppError:
                return False

    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(buy, range(5)))
    assert results.count(True) == 2
    assert portions(new_session, data.pizza_id) == 1
