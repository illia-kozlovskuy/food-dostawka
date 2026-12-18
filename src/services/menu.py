from decimal import Decimal

from sqlalchemy.orm import Session

from src.errors import ConflictError, NotFoundError, ValidationError
from src.models import Dish
from src.repositories import menu


def change_price(session: Session, dish_id: int, price: Decimal, version: int) -> Dish:
    if price <= 0:
        raise ValidationError("Ціна має бути більшою за 0")

    with session.begin():
        updated = menu.update_price(session, dish_id, price, version)
        dish = session.get(Dish, dish_id, populate_existing=True)
        if dish is None:
            raise NotFoundError("Страву не знайдено")
        if not updated:
            raise ConflictError("Страву вже змінив хтось інший, оновіть дані")
    return dish
