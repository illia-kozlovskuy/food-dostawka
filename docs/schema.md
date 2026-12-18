# Схема бази даних

## ER-діаграма

```mermaid
erDiagram
    customer ||--o{ address : "має"
    customer ||--o{ orders : "оформлює"
    restaurant ||--o{ dish : "пропонує"
    category ||--o{ dish : "групує"
    restaurant ||--o{ orders : "готує"
    courier |o--o{ orders : "доставляє"
    orders ||--|{ order_item : "містить"
    dish ||--o{ order_item : "входить у"
    orders ||--|| payment : "оплачується"
    orders ||--|{ order_status_history : "має"
    customer {
        integer customer_id PK
        varchar full_name
        varchar phone
        timestamp created_at
        timestamp updated_at
        timestamp deleted_at
    }
    address {
        integer address_id PK
        integer customer_id FK
        varchar street
        varchar building
        varchar apartment
    }
    restaurant {
        integer restaurant_id PK
        varchar name UK
        numeric min_order_amount
        numeric delivery_fee
        boolean is_active
    }
    category {
        integer category_id PK
        varchar name UK
    }
    dish {
        integer dish_id PK
        integer restaurant_id FK
        integer category_id FK
        varchar name
        numeric price
        integer portions_left
        integer version
    }
    courier {
        integer courier_id PK
        varchar full_name
        varchar phone UK
        courier_status status
    }
    orders {
        integer order_id PK
        integer customer_id FK
        integer restaurant_id FK
        integer courier_id FK
        varchar delivery_address
        numeric delivery_fee
        order_status status
        timestamp created_at
    }
    order_item {
        integer order_id PK,FK
        integer dish_id PK,FK
        smallint quantity
        numeric unit_price
    }
    payment {
        integer payment_id PK
        integer order_id FK,UK
        numeric amount
        payment_method method
        payment_status status
        timestamp paid_at
    }
    order_status_history {
        integer history_id PK
        integer order_id FK
        order_status status
        timestamp changed_at
    }
```

## Таблиці

### Таблиця: `customer`

Призначення: Клієнти сервісу.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| customer_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| full_name | VARCHAR(100) | NOT NULL | Ім'я та прізвище |
| phone | VARCHAR(13) | NOT NULL | Телефон |
| created_at | TIMESTAMP | NOT NULL, DEFAULT now() | Час реєстрації |
| updated_at | TIMESTAMP | NOT NULL, DEFAULT now() | Час останньої зміни |
| deleted_at | TIMESTAMP | NULL | Час м'якого видалення, NULL для активних |

CHECK-обмеження:

- `phone ~ '^\+380[0-9]{9}$'`

Індекси:

- `uq_customer_active_phone`: телефон унікальний лише серед активних клієнтів

### Таблиця: `address`

Призначення: Адреси доставки клієнта.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| address_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| customer_id | INTEGER | FK → customer, NOT NULL | Клієнт |
| street | VARCHAR(100) | NOT NULL | Вулиця |
| building | VARCHAR(10) | NOT NULL | Будинок |
| apartment | VARCHAR(10) | NULL | Квартира |

Індекси:

- `ix_address_customer_id`: адреси клієнта

### Таблиця: `restaurant`

Призначення: Ресторани-партнери.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| restaurant_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| name | VARCHAR(100) | UNIQUE, NOT NULL | Назва |
| min_order_amount | NUMERIC(8, 2) | NOT NULL | Мінімальна сума страв у замовленні |
| delivery_fee | NUMERIC(8, 2) | NOT NULL | Поточна вартість доставки |
| is_active | BOOLEAN | NOT NULL, DEFAULT true | Чи приймає замовлення |

CHECK-обмеження:

- `delivery_fee >= 0`
- `min_order_amount >= 0`

### Таблиця: `category`

Призначення: Категорії страв.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| category_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| name | VARCHAR(50) | UNIQUE, NOT NULL | Назва |

### Таблиця: `dish`

Призначення: Меню ресторанів.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| dish_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| restaurant_id | INTEGER | FK → restaurant, NOT NULL | Ресторан |
| category_id | INTEGER | FK → category, NOT NULL | Категорія |
| name | VARCHAR(100) | NOT NULL | Назва |
| price | NUMERIC(8, 2) | NOT NULL | Поточна ціна |
| portions_left | INTEGER | NOT NULL | Скільки порцій ще можна замовити |
| version | INTEGER | NOT NULL, DEFAULT 1 | Версія для оптимістичного блокування |

CHECK-обмеження:

- `portions_left >= 0`
- `price > 0`

Індекси:

- `ix_dish_category_id`: фільтр меню за категорією
- `uq_dish_restaurant_id_name`: назва страви не повторюється в межах ресторану

### Таблиця: `courier`

Призначення: Кур'єри.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| courier_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| full_name | VARCHAR(100) | NOT NULL | Ім'я та прізвище |
| phone | VARCHAR(13) | UNIQUE, NOT NULL | Телефон |
| status | courier_status | NOT NULL, DEFAULT free | Поточний стан |

CHECK-обмеження:

- `phone ~ '^\+380[0-9]{9}$'`

### Таблиця: `orders`

Призначення: Замовлення. Назва в множині, бо `order` – зарезервоване слово SQL.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| order_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| customer_id | INTEGER | FK → customer, NOT NULL | Клієнт |
| restaurant_id | INTEGER | FK → restaurant, NOT NULL | Ресторан |
| courier_id | INTEGER | FK → courier, NULL | Кур'єр, NULL до призначення |
| delivery_address | VARCHAR(200) | NOT NULL | Адреса на момент замовлення |
| delivery_fee | NUMERIC(8, 2) | NOT NULL | Вартість доставки на момент замовлення |
| status | order_status | NOT NULL, DEFAULT new | Поточний статус |
| created_at | TIMESTAMP | NOT NULL, DEFAULT now() | Час створення |

CHECK-обмеження:

- `delivery_fee >= 0`
- `status NOT IN ('delivering', 'delivered') OR courier_id IS NOT NULL`

Індекси:

- `ix_orders_customer_id_created_at`: історія замовлень клієнта, найновіші першими
- `ix_orders_restaurant_id_created_at`: замовлення ресторану за період
- `uq_orders_courier_delivering`: кур'єр може везти лише одне замовлення одночасно

### Таблиця: `order_item`

Призначення: Страви в замовленні.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| order_id | INTEGER | PK, FK → orders, NOT NULL | Замовлення |
| dish_id | INTEGER | PK, FK → dish, NOT NULL | Страва |
| quantity | SMALLINT | NOT NULL | Кількість порцій |
| unit_price | NUMERIC(8, 2) | NOT NULL | Ціна порції на момент замовлення |

CHECK-обмеження:

- `quantity > 0`
- `unit_price > 0`

Індекси:

- `ix_order_item_dish_id`: продажі конкретної страви

### Таблиця: `payment`

Призначення: Оплата замовлення.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| payment_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| order_id | INTEGER | FK → orders, UNIQUE, NOT NULL | Замовлення |
| amount | NUMERIC(8, 2) | NOT NULL | Сума до сплати разом із доставкою |
| method | payment_method | NOT NULL | Спосіб оплати |
| status | payment_status | NOT NULL | Стан оплати |
| paid_at | TIMESTAMP | NULL | Час оплати |

CHECK-обмеження:

- `(status IN ('paid', 'refunded')) = (paid_at IS NOT NULL)`
- `amount > 0`

### Таблиця: `order_status_history`

Призначення: Історія статусів замовлення.

| Стовпець | Тип | Обмеження | Опис |
|---|---|---|---|
| history_id | INTEGER | PK, NOT NULL, IDENTITY | Ідентифікатор |
| order_id | INTEGER | FK → orders, NOT NULL | Замовлення |
| status | order_status | NOT NULL | Статус |
| changed_at | TIMESTAMP | NOT NULL, DEFAULT now() | Час переходу в цей статус |

Індекси:

- `ix_order_status_history_order_id`: історія одного замовлення

## Перелічувані типи

| Тип | Значення |
|---|---|
| order_status | new, cooking, delivering, delivered, cancelled |
| courier_status | free, busy, offline |
| payment_method | card, cash |
| payment_status | pending, paid, refunded, cancelled |

## Рішення щодо дизайну

### Чому така структура

- **`order_item`** реалізує зв'язок M:N між замовленнями та стравами.
- **`order_status_history`** зберігає час кожного переходу. Завдяки цьому можна порахувати тривалість доставки.
- **`payment`** винесено окремо, бо оплата має власний стан: замовлення готівкою створюється неоплаченим.

### Нормалізація

Таблиці відповідають 3NF: значення атомарні, часткових і транзитивних залежностей усередині таблиць немає.

Деякі значення схожі на дублювання, але фіксують стан на момент замовлення:

- `order_item.unit_price`: ціна страви потім може змінитися
- `orders.delivery_fee`: ресторан може змінити вартість доставки
- `orders.delivery_address`: клієнт може змінити адресу

### Компроміси

- `orders.status` збігається з останнім записом історії. Він потрібен для простих фільтрів, блокування та обмежень. Обидва значення змінюються в одній транзакції.
- `payment.amount` можна обчислити зі страв і вартості доставки. Його збережено, бо це фактично виставлена сума.
- Те, що страви належать ресторану із замовлення, перевіряє застосунок, а не база.
- У замовленні має бути хоча б одна страва. Це теж перевіряє застосунок.

### Видалення

- **М'яке:** клієнт отримує `deleted_at`, його замовлення залишаються для аналітики.
- **Жорстке:** скасоване замовлення видаляється разом зі стравами, оплатою та історією через `ON DELETE CASCADE`.

### Індексування

PostgreSQL автоматично індексує первинні ключі та `UNIQUE`, але не зовнішні ключі. Тому індекси додано для зовнішніх ключів, за якими виконуються пошук, з'єднання або каскадне видалення. Два часткові унікальні індекси також реалізують бізнес-правила.
