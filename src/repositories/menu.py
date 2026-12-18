from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.models import Category, Dish, Restaurant


def get_restaurant(session: Session, restaurant_id: int) -> Restaurant | None:
    return session.get(Restaurant, restaurant_id)


def lock_dishes(session: Session, dish_ids: list[int]) -> dict[int, Dish]:
    dishes = session.scalars(
        select(Dish).where(Dish.dish_id.in_(dish_ids)).order_by(Dish.dish_id).with_for_update()
    )
    return {dish.dish_id: dish for dish in dishes}


def find_dishes(
    session: Session,
    restaurant_id: int | None = None,
    category: str | None = None,
    max_price: Decimal | None = None,
    name: str | None = None,
    limit: int = 20,
    offset: int = 0,
):
    query = (
        select(
            Dish.dish_id,
            Dish.name,
            Restaurant.name.label("restaurant"),
            Category.name.label("category"),
            Dish.price,
            Dish.portions_left,
            Dish.version,
        )
        .join(Restaurant, Restaurant.restaurant_id == Dish.restaurant_id)
        .join(Category, Category.category_id == Dish.category_id)
        .where(Restaurant.is_active, Dish.portions_left > 0)
    )
    if restaurant_id is not None:
        query = query.where(Dish.restaurant_id == restaurant_id)
    if category is not None:
        query = query.where(Category.name == category)
    if max_price is not None:
        query = query.where(Dish.price <= max_price)
    if name is not None:
        query = query.where(Dish.name.icontains(name, autoescape=True))
    query = query.order_by(Dish.price, Dish.dish_id).limit(limit).offset(offset)
    return session.execute(query).mappings().all()


def update_price(session: Session, dish_id: int, price: Decimal, version: int) -> bool:
    result = session.execute(
        update(Dish)
        .where(Dish.dish_id == dish_id, Dish.version == version)
        .values(price=price, version=Dish.version + 1)
    )
    return result.rowcount == 1
