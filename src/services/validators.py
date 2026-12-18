import re
from decimal import Decimal

from src.errors import ConflictError, ValidationError
from src.models import OrderStatus

ALLOWED_TRANSITIONS = {
    OrderStatus.NEW: {OrderStatus.COOKING, OrderStatus.CANCELLED},
    OrderStatus.COOKING: {OrderStatus.DELIVERING, OrderStatus.CANCELLED},
    OrderStatus.DELIVERING: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}


def validate_phone(phone: str) -> None:
    if not re.fullmatch(r"\+380[0-9]{9}", phone):
        raise ValidationError("Телефон має бути у форматі +380XXXXXXXXX")


def validate_text(value: str, field: str) -> None:
    if not value.strip():
        raise ValidationError(f"Поле «{field}» не може бути порожнім")


def validate_items(items: dict[int, int]) -> None:
    if not items:
        raise ValidationError("Замовлення має містити хоча б одну страву")
    if any(quantity < 1 or quantity > 50 for quantity in items.values()):
        raise ValidationError("Кількість порцій має бути від 1 до 50")


def validate_transition(current: OrderStatus, new: OrderStatus) -> None:
    if new not in ALLOWED_TRANSITIONS[current]:
        raise ConflictError(f"Не можна змінити статус з {current} на {new}")


def calculate_total(lines: list[tuple[Decimal, int]]) -> Decimal:
    return sum((price * quantity for price, quantity in lines), Decimal("0.00"))
