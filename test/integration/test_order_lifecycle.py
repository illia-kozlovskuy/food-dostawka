from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import func, select

from src.errors import ConflictError, NotFoundError, ValidationError
from src.models import (
    Courier,
    CourierStatus,
    Dish,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Payment,
    PaymentMethod,
    PaymentStatus,
)
from src.services import orders
from test.helpers import make_delivered_order, make_order


def courier_status(new_session, courier_id):
    with new_session() as check:
        return check.get(Courier, courier_id).status


def make_cooking_order(session, data):
    order = make_order(session, data, {data.pizza_id: 1})
    return orders.change_status(session, order.order_id, OrderStatus.COOKING)


def test_full_lifecycle(session, new_session, data):
    order = make_delivered_order(session, data, method=PaymentMethod.CASH)
    assert order.status == OrderStatus.DELIVERED
    assert order.payment.status == PaymentStatus.PAID
    assert order.payment.paid_at is not None
    assert [h.status for h in order.history] == ["new", "cooking", "delivering", "delivered"]
    assert courier_status(new_session, data.courier_ids[0]) == CourierStatus.FREE


def test_assign_courier_makes_him_busy(session, new_session, data):
    order = make_cooking_order(session, data)
    order = orders.assign_courier(session, order.order_id, data.courier_ids[0])
    assert order.status == OrderStatus.DELIVERING
    assert courier_status(new_session, data.courier_ids[0]) == CourierStatus.BUSY


def test_busy_courier_cannot_take_second_order(session, new_session, data):
    first = make_cooking_order(session, data)
    second = make_cooking_order(session, data)
    orders.assign_courier(session, first.order_id, data.courier_ids[0])
    with pytest.raises(ConflictError):
        orders.assign_courier(session, second.order_id, data.courier_ids[0])
    with new_session() as check:
        assert check.get(Order, second.order_id).status == OrderStatus.COOKING


def test_concurrent_assignments_take_courier_once(session, new_session, data):
    order_ids = [make_cooking_order(session, data).order_id for _ in range(2)]

    def assign(order_id):
        with new_session() as own:
            try:
                orders.assign_courier(own, order_id, data.courier_ids[0])
                return True
            except ConflictError:
                return False

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(assign, order_ids)) == [False, True]


def test_assign_unknown_courier(session, data):
    order = make_cooking_order(session, data)
    with pytest.raises(NotFoundError):
        orders.assign_courier(session, order.order_id, 999)


def test_delivering_requires_courier(session, data):
    order = make_cooking_order(session, data)
    with pytest.raises(ValidationError):
        orders.change_status(session, order.order_id, OrderStatus.DELIVERING)


def test_cannot_skip_statuses(session, data):
    order = make_order(session, data)
    with pytest.raises(ConflictError):
        orders.change_status(session, order.order_id, OrderStatus.DELIVERED)


@pytest.mark.parametrize(
    ("method", "expected"),
    [
        (PaymentMethod.CARD, PaymentStatus.REFUNDED),
        (PaymentMethod.CASH, PaymentStatus.CANCELLED),
    ],
)
def test_cancel_returns_portions_and_payment(session, new_session, data, method, expected):
    order = make_order(session, data, {data.pizza_id: 3}, method)
    order = orders.change_status(session, order.order_id, OrderStatus.CANCELLED)
    assert order.payment.status == expected
    with new_session() as check:
        assert check.get(Dish, data.pizza_id).portions_left == 5


def test_delete_cancelled_order_removes_related_rows(session, new_session, data):
    order = make_order(session, data)
    orders.change_status(session, order.order_id, OrderStatus.CANCELLED)
    orders.delete_order(session, order.order_id)
    with new_session() as check:
        for model in (Order, OrderItem, Payment, OrderStatusHistory):
            assert check.scalar(select(func.count()).select_from(model)) == 0
        assert check.get(Dish, data.pizza_id) is not None


def test_active_order_cannot_be_deleted(session, new_session, data):
    order = make_order(session, data)
    with pytest.raises(ConflictError):
        orders.delete_order(session, order.order_id)
    with new_session() as check:
        assert check.get(Order, order.order_id) is not None


def test_unknown_order(session, data):
    with pytest.raises(NotFoundError):
        orders.get_order(session, 999)
    session.rollback()
    with pytest.raises(NotFoundError):
        orders.change_status(session, 999, OrderStatus.COOKING)
    with pytest.raises(NotFoundError):
        orders.assign_courier(session, 999, data.courier_ids[0])
    with pytest.raises(NotFoundError):
        orders.delete_order(session, 999)
