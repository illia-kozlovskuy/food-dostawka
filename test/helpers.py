from src.models import OrderStatus, PaymentMethod
from src.services import orders


def make_order(session, data, items=None, method=PaymentMethod.CARD):
    return orders.create_order(
        session,
        customer_id=data.customer_id,
        address_id=data.address_id,
        restaurant_id=data.restaurant_id,
        items=items or {data.pizza_id: 1, data.lemonade_id: 2},
        payment_method=method,
    )


def make_delivered_order(session, data, items=None, method=PaymentMethod.CARD):
    order = make_order(session, data, items, method)
    orders.change_status(session, order.order_id, OrderStatus.COOKING)
    orders.assign_courier(session, order.order_id, data.courier_ids[0])
    return orders.change_status(session, order.order_id, OrderStatus.DELIVERED)
