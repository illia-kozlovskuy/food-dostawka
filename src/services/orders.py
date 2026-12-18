from sqlalchemy import func
from sqlalchemy.orm import Session

from src.errors import ConflictError, NotFoundError, ValidationError
from src.models import (
    CourierStatus,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Payment,
    PaymentMethod,
    PaymentStatus,
)
from src.repositories import customers, menu, orders
from src.services.validators import calculate_total, validate_items, validate_transition


def get_order(session: Session, order_id: int) -> Order:
    order = orders.get(session, order_id)
    if order is None:
        raise NotFoundError("Замовлення не знайдено")
    return order


def create_order(
    session: Session,
    customer_id: int,
    address_id: int,
    restaurant_id: int,
    items: dict[int, int],
    payment_method: PaymentMethod,
) -> Order:
    validate_items(items)

    with session.begin():
        if customers.lock_active(session, customer_id, shared=True) is None:
            raise NotFoundError("Клієнта не знайдено")
        address = customers.get_address(session, customer_id, address_id)
        if address is None:
            raise NotFoundError("Адресу клієнта не знайдено")
        restaurant = menu.get_restaurant(session, restaurant_id)
        if restaurant is None or not restaurant.is_active:
            raise NotFoundError("Ресторан не знайдено або він не працює")

        dishes = menu.lock_dishes(session, list(items))
        for dish_id, quantity in items.items():
            dish = dishes.get(dish_id)
            if dish is None or dish.restaurant_id != restaurant_id:
                raise NotFoundError(f"Страви {dish_id} немає в меню ресторану")
            if dish.portions_left < quantity:
                raise ConflictError(
                    f"«{dish.name}»: залишилось порцій {dish.portions_left}, потрібно {quantity}"
                )

        total = calculate_total([(dishes[i].price, quantity) for i, quantity in items.items()])
        if total < restaurant.min_order_amount:
            raise ValidationError(f"Мінімальна сума замовлення: {restaurant.min_order_amount}")

        for dish_id, quantity in items.items():
            dishes[dish_id].portions_left -= quantity

        paid = payment_method == PaymentMethod.CARD
        apartment = f", кв. {address.apartment}" if address.apartment else ""
        order = Order(
            customer_id=customer_id,
            restaurant_id=restaurant_id,
            delivery_address=f"{address.street}, {address.building}{apartment}",
            delivery_fee=restaurant.delivery_fee,
            status=OrderStatus.NEW,
            items=[
                OrderItem(dish_id=i, quantity=quantity, unit_price=dishes[i].price)
                for i, quantity in items.items()
            ],
            payment=Payment(
                amount=total + restaurant.delivery_fee,
                method=payment_method,
                status=PaymentStatus.PAID if paid else PaymentStatus.PENDING,
                paid_at=func.now() if paid else None,
            ),
            history=[OrderStatusHistory(status=OrderStatus.NEW)],
        )
        session.add(order)
        session.flush()
        return get_order(session, order.order_id)


def assign_courier(session: Session, order_id: int, courier_id: int) -> Order:
    with session.begin():
        order = orders.lock(session, order_id)
        if order is None:
            raise NotFoundError("Замовлення не знайдено")
        validate_transition(order.status, OrderStatus.DELIVERING)
        courier = orders.lock_courier(session, courier_id)
        if courier is None:
            raise NotFoundError("Кур'єра не знайдено")
        if courier.status != CourierStatus.FREE:
            raise ConflictError("Кур'єр зараз недоступний")

        courier.status = CourierStatus.BUSY
        order.courier_id = courier_id
        order.status = OrderStatus.DELIVERING
        session.add(OrderStatusHistory(order_id=order_id, status=OrderStatus.DELIVERING))
        return get_order(session, order_id)


def change_status(session: Session, order_id: int, new_status: OrderStatus) -> Order:
    if new_status == OrderStatus.DELIVERING:
        raise ValidationError("Щоб почати доставку, призначте кур'єра")

    with session.begin():
        order = orders.lock(session, order_id)
        if order is None:
            raise NotFoundError("Замовлення не знайдено")
        validate_transition(order.status, new_status)

        if new_status == OrderStatus.CANCELLED:
            return_portions(session, order)
            cancel_payment(order.payment)
        if new_status == OrderStatus.DELIVERED:
            orders.lock_courier(session, order.courier_id).status = CourierStatus.FREE
            receive_payment(order.payment)

        order.status = new_status
        session.add(OrderStatusHistory(order_id=order_id, status=new_status))
        return get_order(session, order_id)


def return_portions(session: Session, order: Order) -> None:
    dishes = menu.lock_dishes(session, [item.dish_id for item in order.items])
    for item in order.items:
        dishes[item.dish_id].portions_left += item.quantity


def cancel_payment(payment: Payment) -> None:
    if payment.status == PaymentStatus.PAID:
        payment.status = PaymentStatus.REFUNDED
    else:
        payment.status = PaymentStatus.CANCELLED


def receive_payment(payment: Payment) -> None:
    if payment.status == PaymentStatus.PENDING:
        payment.status = PaymentStatus.PAID
        payment.paid_at = func.now()


def delete_order(session: Session, order_id: int) -> None:
    with session.begin():
        order = orders.lock(session, order_id)
        if order is None:
            raise NotFoundError("Замовлення не знайдено")
        if order.status != OrderStatus.CANCELLED:
            raise ConflictError("Видалити можна лише скасоване замовлення")
        orders.remove(session, order_id)
