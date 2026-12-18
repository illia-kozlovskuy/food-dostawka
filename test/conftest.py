from decimal import Decimal
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import sessionmaker

from src.config import DATABASE_URL
from src.database import get_session
from src.main import app
from src.models import Address, Base, Category, Courier, Customer, Dish, Restaurant


@pytest.fixture(scope="session")
def engine():
    main_url = make_url(DATABASE_URL)
    test_url = main_url.set(database=f"{main_url.database}_test")

    admin = create_engine(main_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{test_url.database}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{test_url.database}"'))
    admin.dispose()

    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", test_url.render_as_string(hide_password=False))
    command.upgrade(config, "head")

    test_engine = create_engine(test_url)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def new_session(engine):
    tables = ", ".join(Base.metadata.tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    return sessionmaker(engine, expire_on_commit=False)


@pytest.fixture
def session(new_session):
    with new_session() as session:
        yield session


@pytest.fixture
def data(new_session):
    with new_session.begin() as session:
        pizza = Category(name="Піца")
        drinks = Category(name="Напої")
        first = Restaurant(name="Піцерія", min_order_amount=200, delivery_fee=60)
        second = Restaurant(name="Кафе", min_order_amount=0, delivery_fee=40)
        session.add_all([pizza, drinks, first, second])
        session.flush()

        def dish(restaurant, category, name, price, portions):
            return Dish(
                restaurant_id=restaurant.restaurant_id,
                category_id=category.category_id,
                name=name,
                price=Decimal(price),
                portions_left=portions,
            )

        margherita = dish(first, pizza, "Маргарита", "200.00", 5)
        lemonade = dish(first, drinks, "Лимонад", "50.00", 10)
        tea = dish(second, drinks, "Чай", "30.00", 10)
        customer = Customer(full_name="Олена Мельник", phone="+380000000001")
        customer.addresses = [Address(street="Хрещатик", building="12", apartment="5")]
        couriers = [
            Courier(full_name="Максим Руденко", phone="+380000000101"),
            Courier(full_name="Юлія Савчук", phone="+380000000102"),
        ]
        session.add_all([margherita, lemonade, tea, customer, *couriers])
        session.flush()

        return SimpleNamespace(
            customer_id=customer.customer_id,
            address_id=customer.addresses[0].address_id,
            restaurant_id=first.restaurant_id,
            pizza_id=margherita.dish_id,
            lemonade_id=lemonade.dish_id,
            tea_id=tea.dish_id,
            courier_ids=[courier.courier_id for courier in couriers],
        )


@pytest.fixture
def client(new_session):
    def override():
        with new_session() as session:
            yield session

    app.dependency_overrides[get_session] = override
    yield TestClient(app)
    app.dependency_overrides.clear()
