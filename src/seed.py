import random
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from src.database import SessionLocal
from src.models import (
    Address,
    Category,
    Courier,
    Customer,
    Dish,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Restaurant,
)
from src.services.validators import calculate_total

CATEGORIES = ["Піца", "Суші", "Бургери", "Супи", "Напої"]

MENU = {
    ("Піца Подільська", 200, 60): [
        ("Маргарита", "Піца", 189),
        ("Пепероні", "Піца", 229),
        ("Чотири сири", "Піца", 259),
        ("Лимонад", "Напої", 65),
    ],
    ("Суші на Лук'янівці", 300, 80): [
        ("Філадельфія", "Суші", 285),
        ("Каліфорнія", "Суші", 245),
        ("Рол з огірком", "Суші", 110),
        ("Місо-суп", "Супи", 95),
    ],
    ("Бургерна «Вогонь»", 150, 50): [
        ("Класичний бургер", "Бургери", 175),
        ("Подвійний чизбургер", "Бургери", 235),
        ("Бургер з грибами", "Бургери", 205),
        ("Домашній узвар", "Напої", 45),
    ],
}

CUSTOMERS = [
    ("Олена Мельник", "Хрещатик", "12", "5"),
    ("Андрій Коваль", "Саксаганського", "41", "17"),
    ("Марія Шевчук", "Борщагівська", "126", None),
    ("Тарас Бондар", "Антоновича", "8", "3"),
    ("Ірина Ткаченко", "Січових Стрільців", "60", "21"),
]

COURIERS = ["Максим Руденко", "Юлія Савчук", "Денис Поліщук"]

START = datetime(2026, 10, 1, 11, 0)
ORDERS = 60


def seed(session) -> bool:
    if session.scalar(select(Restaurant.restaurant_id).limit(1)) is not None:
        return False

    rng = random.Random(54)
    categories = {name: Category(name=name) for name in CATEGORIES}
    session.add_all(categories.values())
    session.flush()

    menu = []
    for (name, min_amount, fee), dishes in MENU.items():
        restaurant = Restaurant(name=name, min_order_amount=min_amount, delivery_fee=fee)
        session.add(restaurant)
        session.flush()
        dish_rows = [
            Dish(
                restaurant_id=restaurant.restaurant_id,
                category_id=categories[category].category_id,
                name=dish_name,
                price=Decimal(price),
                portions_left=30,
            )
            for dish_name, category, price in dishes
        ]
        session.add_all(dish_rows)
        session.flush()
        menu.append((restaurant, dish_rows))

    customers = []
    for number, (name, street, building, apartment) in enumerate(CUSTOMERS, 1):
        customer = Customer(
            full_name=name, phone=f"+38000000000{number}", created_at=START, updated_at=START
        )
        customer.addresses = [Address(street=street, building=building, apartment=apartment)]
        session.add(customer)
        session.flush()
        customers.append(customer)

    couriers = [
        Courier(full_name=name, phone=f"+38000000010{number}")
        for number, name in enumerate(COURIERS, 1)
    ]
    session.add_all(couriers)
    session.flush()

    for number in range(ORDERS):
        created = START + timedelta(days=number * 75 // ORDERS, minutes=rng.randrange(0, 540))
        add_order(session, rng, created, rng.choice(customers), *rng.choice(menu), couriers)
    return True


def add_order(session, rng, created, customer, restaurant, dishes, couriers) -> None:
    items = [
        OrderItem(dish_id=dish.dish_id, quantity=rng.randint(1, 3), unit_price=dish.price)
        for dish in rng.sample(dishes, 2)
    ]
    while (
        calculate_total([(i.unit_price, i.quantity) for i in items]) < restaurant.min_order_amount
    ):
        items[0].quantity += 1

    cancelled = rng.random() < 0.1
    courier_index = rng.randrange(len(couriers))
    cooking = created + timedelta(minutes=rng.randint(2, 8))
    delivering = cooking + timedelta(minutes=rng.randint(15, 30))
    delivered = delivering + timedelta(minutes=rng.randint(12, 30) + courier_index * 5)

    if cancelled:
        steps = [(OrderStatus.NEW, created), (OrderStatus.CANCELLED, cooking)]
    else:
        steps = [
            (OrderStatus.NEW, created),
            (OrderStatus.COOKING, cooking),
            (OrderStatus.DELIVERING, delivering),
            (OrderStatus.DELIVERED, delivered),
        ]

    address = customer.addresses[0]
    apartment = f", кв. {address.apartment}" if address.apartment else ""
    session.add(
        Order(
            customer_id=customer.customer_id,
            restaurant_id=restaurant.restaurant_id,
            courier_id=None if cancelled else couriers[courier_index].courier_id,
            delivery_address=f"{address.street}, {address.building}{apartment}",
            delivery_fee=restaurant.delivery_fee,
            status=steps[-1][0],
            created_at=created,
            items=items,
            payment=Payment(
                amount=calculate_total([(i.unit_price, i.quantity) for i in items])
                + restaurant.delivery_fee,
                method=PaymentMethod.CARD,
                status=PaymentStatus.REFUNDED if cancelled else PaymentStatus.PAID,
                paid_at=created,
            ),
            history=[OrderStatusHistory(status=status, changed_at=at) for status, at in steps],
        )
    )
    session.flush()


if __name__ == "__main__":
    with SessionLocal.begin() as db:
        print("Демо-дані додано" if seed(db) else "Дані вже є, нічого не змінено")
