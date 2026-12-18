# Доставка їжі

Курсова робота з баз даних. Backend сервісу, у якому клієнти замовляють страви з ресторанів, а кур'єри їх доставляють.

**Виконав:** Козловський Ілля Олегович, група ІМ-54 (індивідуально)

## Технології

| Що | Чим |
|---|---|
| Мова | Python 3.13 |
| База даних | PostgreSQL 17.5 |
| ORM | SQLAlchemy 2.1 |
| Міграції | Alembic |
| API | FastAPI |
| Тести | pytest, pytest-cov |
| Контейнери | Docker Compose |

## Запуск

Потрібен лише Docker.

```bash
docker compose up -d --build
```

Застосунок сам застосує міграції та додасть демо-дані.

- Інтерактивна документація API: http://localhost:8000/docs
- База даних: `localhost:5433`, база `food_delivery`, користувач `food`, пароль `food_password`

Інші налаштування бази можна задати у файлі `.env` за зразком `.env.example`.

Переглянути журнал застосунку:

```bash
docker compose logs app
```

Зупинити, а також видалити базу разом із даними:

```bash
docker compose down
docker compose down -v
```

## Тести

Тести самі створюють окрему базу `food_delivery_test`, тому демо-дані не змінюються.

Усі тести з покриттям:

```bash
docker compose run --rm app pytest --cov=src
```

Один файл:

```bash
docker compose run --rm app pytest test/integration/test_create_order.py
```

Ці ж тести автоматично запускаються на GitHub після кожного push, результат видно на вкладці **Actions**.

## Структура

| Шлях | Що містить |
|---|---|
| `src/models.py` | Моделі таблиць, обмеження та індекси |
| `src/repositories/` | Запити до бази, аналітика в `analytics.py` |
| `src/services/` | Бізнес-логіка, перевірки та транзакції |
| `src/main.py`, `src/schemas.py` | API та формат даних |
| `src/seed.py` | Демо-дані |
| `migrations/` | Міграції: таблиці, потім індекси |
| `test/unit/`, `test/integration/` | Тести |
| `.github/workflows/check.yml` | Автоматична перевірка на GitHub |
| `docs/schema.md` | ER-діаграма та опис таблиць |
| `docs/queries.md` | Аналітичні запити з поясненнями |

## Сценарії

| Вимога | Реалізація | Що відбувається |
|---|---|---|
| Створення | `create_order` | Замовлення, страви, оплата та історія створюються разом, кількість порцій зменшується |
| Створення | `register_customer` | Клієнт створюється разом з адресою |
| Оновлення, песимістичне блокування | `change_status`, `assign_courier` | `SELECT ... FOR UPDATE`, перевірка поточного статусу, зміна пов'язаних таблиць |
| Оновлення, оптимістичне блокування | `change_price` | Ціна змінюється, лише якщо версія страви не змінилась |
| Жорстке видалення | `delete_order` | Скасоване замовлення видаляється з пов'язаними записами |
| М'яке видалення | `deactivate_customer` | Клієнт отримує `deleted_at` |
| Прості запити | `find_dishes`, `find_by_customer` | Фільтри, JOIN, сортування, LIMIT і OFFSET |
| Аналітика | `monthly_revenue`, `top_dishes`, `courier_speed` | CTE, віконні функції, GROUP BY, HAVING |

Якщо під час сценарію виникає помилка, транзакція повністю скасовується.

### Статуси замовлення

```mermaid
stateDiagram-v2
    [*] --> new
    new --> cooking
    new --> cancelled
    cooking --> delivering
    cooking --> cancelled
    delivering --> delivered
```

Після скасування порції повертаються в меню, а оплата карткою позначається як повернена.

## Приклади

Запити зручно виконувати на сторінці http://localhost:8000/docs.

Меню до 100 грн: `GET /dishes?max_price=100`

Нове замовлення: `POST /orders`

```json
{
  "customer_id": 1,
  "address_id": 1,
  "restaurant_id": 1,
  "items": {"1": 2, "4": 1},
  "payment_method": "card"
}
```

У полі `items` ключ – це `dish_id`, а значення – кількість порцій.

Далі з отриманим `order_id`:

1. `PATCH /orders/{order_id}/status` з `{"status": "cooking"}`
2. `POST /orders/{order_id}/courier` з `{"courier_id": 1}`
3. `PATCH /orders/{order_id}/status` з `{"status": "delivered"}`

Аналітика: `GET /analytics/monthly-revenue`, `GET /analytics/top-dishes`, `GET /analytics/courier-speed`

### Помилки

| Код | Коли |
|---|---|
| 400 | Порушено правило, наприклад замала сума замовлення |
| 404 | Запис не знайдено |
| 409 | Конфлікт: бракує порцій, кур'єр зайнятий, дані вже змінились |
| 422 | Неправильний формат запиту |
