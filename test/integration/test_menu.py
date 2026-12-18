from decimal import Decimal

import pytest

from src.errors import ConflictError, NotFoundError, ValidationError
from src.models import Dish
from src.repositories import menu as menu_repository
from src.services import menu


def names(rows):
    return [row["name"] for row in rows]


def test_dishes_are_sorted_by_price(session, data):
    assert names(menu_repository.find_dishes(session)) == ["Чай", "Лимонад", "Маргарита"]


def test_filters(session, data):
    find = menu_repository.find_dishes
    assert names(find(session, restaurant_id=data.restaurant_id)) == ["Лимонад", "Маргарита"]
    assert names(find(session, category="Напої", max_price=Decimal("40"))) == ["Чай"]
    assert names(find(session, name="Марг")) == ["Маргарита"]
    assert names(find(session, name="%")) == []


def test_pagination(session, data):
    assert names(menu_repository.find_dishes(session, limit=1, offset=1)) == ["Лимонад"]


def test_sold_out_dish_is_hidden(new_session, data):
    with new_session.begin() as session:
        session.get(Dish, data.tea_id).portions_left = 0
    with new_session() as session:
        assert "Чай" not in names(menu_repository.find_dishes(session))


def test_change_price(session, data):
    dish = menu.change_price(session, data.pizza_id, Decimal("220.00"), 1)
    assert (dish.price, dish.version) == (Decimal("220.00"), 2)


def test_stale_version_is_rejected(new_session, data):
    with new_session() as first:
        menu.change_price(first, data.pizza_id, Decimal("220.00"), 1)
    with new_session() as second, pytest.raises(ConflictError):
        menu.change_price(second, data.pizza_id, Decimal("180.00"), 1)
    with new_session() as check:
        assert check.get(Dish, data.pizza_id).price == Decimal("220.00")


def test_change_price_errors(session, data):
    with pytest.raises(ValidationError):
        menu.change_price(session, data.pizza_id, Decimal("0"), 1)
    with pytest.raises(NotFoundError):
        menu.change_price(session, 999, Decimal("10"), 1)
