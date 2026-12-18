from decimal import Decimal

import pytest

from src.errors import ConflictError, ValidationError
from src.models import OrderStatus
from src.services.validators import (
    calculate_total,
    validate_items,
    validate_phone,
    validate_text,
    validate_transition,
)


def test_calculate_total():
    assert calculate_total([(Decimal("10.00"), 2), (Decimal("15.50"), 1)]) == Decimal("35.50")


def test_valid_phone():
    validate_phone("+380000000001")


@pytest.mark.parametrize("phone", ["", "0501234567", "+38000000000", "+380abcdefghi"])
def test_invalid_phone(phone):
    with pytest.raises(ValidationError):
        validate_phone(phone)


def test_empty_text():
    with pytest.raises(ValidationError):
        validate_text("   ", "ім'я")


@pytest.mark.parametrize("items", [{}, {1: 0}, {1: -2}, {1: 51}])
def test_invalid_items(items):
    with pytest.raises(ValidationError):
        validate_items(items)


def test_allowed_transition():
    validate_transition(OrderStatus.NEW, OrderStatus.COOKING)


@pytest.mark.parametrize(
    ("current", "new"),
    [
        (OrderStatus.NEW, OrderStatus.DELIVERED),
        (OrderStatus.DELIVERING, OrderStatus.CANCELLED),
        (OrderStatus.DELIVERED, OrderStatus.NEW),
        (OrderStatus.CANCELLED, OrderStatus.COOKING),
    ],
)
def test_forbidden_transition(current, new):
    with pytest.raises(ConflictError):
        validate_transition(current, new)
