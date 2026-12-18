from decimal import Decimal
from typing import Annotated

from fastapi import Depends, FastAPI, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from src import schemas
from src.database import get_session
from src.errors import AppError, ConflictError, NotFoundError
from src.models import OrderStatus
from src.repositories import analytics, menu, orders
from src.services import customers as customer_service
from src.services import menu as menu_service
from src.services import orders as order_service

app = FastAPI(title="Доставка їжі")

Db = Annotated[Session, Depends(get_session)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@app.exception_handler(AppError)
def handle_app_error(request, error: AppError):
    code = 400
    if isinstance(error, NotFoundError):
        code = 404
    if isinstance(error, ConflictError):
        code = 409
    return JSONResponse(status_code=code, content={"error": str(error)})


@app.post("/customers", status_code=201, response_model=schemas.CustomerOut)
def register_customer(data: schemas.CustomerIn, db: Db):
    return customer_service.register_customer(db, **data.model_dump())


@app.get("/customers/{customer_id}", response_model=schemas.CustomerOut)
def get_customer(customer_id: int, db: Db):
    return customer_service.get_customer(db, customer_id)


@app.delete("/customers/{customer_id}", status_code=204)
def deactivate_customer(customer_id: int, db: Db):
    customer_service.deactivate_customer(db, customer_id)


@app.get("/customers/{customer_id}/orders")
def get_customer_orders(
    customer_id: int,
    db: Db,
    status: OrderStatus | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
):
    return orders.find_by_customer(db, customer_id, status, limit, offset)


@app.get("/dishes")
def find_dishes(
    db: Db,
    restaurant_id: int | None = None,
    category: str | None = None,
    max_price: Decimal | None = None,
    name: str | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
):
    return menu.find_dishes(db, restaurant_id, category, max_price, name, limit, offset)


@app.patch("/dishes/{dish_id}/price", response_model=schemas.DishOut)
def change_price(dish_id: int, data: schemas.PriceIn, db: Db):
    return menu_service.change_price(db, dish_id, data.price, data.version)


@app.post("/orders", status_code=201, response_model=schemas.OrderOut)
def create_order(data: schemas.OrderIn, db: Db):
    return order_service.create_order(db, **data.model_dump())


@app.get("/orders/{order_id}", response_model=schemas.OrderOut)
def get_order(order_id: int, db: Db):
    return order_service.get_order(db, order_id)


@app.patch("/orders/{order_id}/status", response_model=schemas.OrderOut)
def change_status(order_id: int, data: schemas.StatusIn, db: Db):
    return order_service.change_status(db, order_id, data.status)


@app.post("/orders/{order_id}/courier", response_model=schemas.OrderOut)
def assign_courier(order_id: int, data: schemas.CourierIn, db: Db):
    return order_service.assign_courier(db, order_id, data.courier_id)


@app.delete("/orders/{order_id}", status_code=204)
def delete_order(order_id: int, db: Db):
    order_service.delete_order(db, order_id)


@app.get("/analytics/monthly-revenue")
def monthly_revenue(db: Db):
    return analytics.monthly_revenue(db)


@app.get("/analytics/top-dishes")
def top_dishes(db: Db, top: Limit = 3):
    return analytics.top_dishes(db, top)


@app.get("/analytics/courier-speed")
def courier_speed(db: Db, min_deliveries: Limit = 1):
    return analytics.courier_speed(db, min_deliveries)
