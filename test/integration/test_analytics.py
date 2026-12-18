from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import func, select, update

from src.models import Order, OrderStatus, OrderStatusHistory, Restaurant
from src.repositories import analytics
from src.seed import seed
from src.services import orders
from test.helpers import make_delivered_order, make_order


def set_created(new_session, order_id, created):
    with new_session.begin() as session:
        session.execute(update(Order).where(Order.order_id == order_id).values(created_at=created))


def set_times(new_session, order_id, start, finish):
    with new_session.begin() as session:
        for status, at in ((OrderStatus.DELIVERING, start), (OrderStatus.DELIVERED, finish)):
            session.execute(
                update(OrderStatusHistory)
                .where(
                    OrderStatusHistory.order_id == order_id,
                    OrderStatusHistory.status == status,
                )
                .values(changed_at=at)
            )


def test_monthly_revenue(session, new_session, data):
    first = make_delivered_order(session, data, {data.pizza_id: 1})
    second = make_delivered_order(session, data, {data.pizza_id: 1, data.lemonade_id: 2})
    cancelled = make_order(session, data, {data.pizza_id: 1})
    orders.change_status(session, cancelled.order_id, OrderStatus.CANCELLED)
    set_created(new_session, first.order_id, datetime(2026, 10, 5))
    set_created(new_session, second.order_id, datetime(2026, 11, 5))

    with new_session() as check:
        rows = analytics.monthly_revenue(check)
    assert [(r["month"], r["orders"], r["revenue"], r["growth_percent"]) for r in rows] == [
        (date(2026, 10, 1), 1, Decimal("200.00"), None),
        (date(2026, 11, 1), 1, Decimal("300.00"), Decimal("50.0")),
    ]


def test_top_dishes(session, new_session, data):
    make_delivered_order(session, data, {data.pizza_id: 1, data.lemonade_id: 6})
    with new_session() as check:
        rows = analytics.top_dishes(check, top=1)
        assert [(r["dish"], r["portions"], r["revenue"]) for r in rows] == [
            ("Лимонад", 6, Decimal("300.00"))
        ]
        assert [r["place"] for r in analytics.top_dishes(check)] == [1, 2]


def test_courier_speed(session, new_session, data):
    for minutes in (20, 40):
        order = make_delivered_order(session, data, {data.pizza_id: 1})
        set_times(
            new_session,
            order.order_id,
            datetime(2026, 12, 1, 12, 0),
            datetime(2026, 12, 1, 12, minutes),
        )
    with new_session() as check:
        row = analytics.courier_speed(check)[0]
        assert (row["deliveries"], row["avg_minutes"], row["max_minutes"]) == (2, 30, 40)
        assert analytics.courier_speed(check, min_deliveries=3) == []


def test_seed_runs_once(new_session):
    with new_session.begin() as session:
        assert seed(session) is True
    with new_session.begin() as session:
        assert seed(session) is False
        assert session.scalar(select(func.count()).select_from(Restaurant)) == 3
        assert session.scalar(select(func.count()).select_from(Order)) == 60
        assert len(analytics.top_dishes(session)) == 9
