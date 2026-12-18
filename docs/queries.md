# Складні аналітичні запити

SQL-код лежить у `src/repositories/analytics.py`. Значення передаються параметрами, а не вставляються в рядок, тому SQL-ін'єкція неможлива.

Результати отримано на демо-даних із `src/seed.py`.

## Запит 1: Місячний дохід ресторанів і його зміна

**Бізнес-питання:** Як змінюється дохід кожного ресторану від місяця до місяця?

```sql
WITH monthly AS (
    SELECT r.restaurant_id,
           r.name AS restaurant,
           DATE_TRUNC('month', o.created_at)::date AS month,
           COUNT(DISTINCT o.order_id) AS orders,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM orders o
    JOIN order_item oi ON oi.order_id = o.order_id
    JOIN restaurant r ON r.restaurant_id = o.restaurant_id
    WHERE o.status = 'delivered'
    GROUP BY r.restaurant_id, r.name, DATE_TRUNC('month', o.created_at)
),
compared AS (
    SELECT *,
           LAG(revenue) OVER (PARTITION BY restaurant_id ORDER BY month) AS previous_revenue
    FROM monthly
)
SELECT restaurant,
       month,
       orders,
       revenue,
       previous_revenue,
       ROUND((revenue - previous_revenue) * 100 / previous_revenue, 1) AS growth_percent
FROM compared
ORDER BY restaurant_id, month
```

**Пояснення:**

- CTE `monthly` з'єднує замовлення, страви в них і ресторани та рахує дохід за місяць
- `COUNT(DISTINCT o.order_id)` потрібен, бо після з'єднання зі стравами одне замовлення займає кілька рядків
- Віконна функція `LAG` бере дохід цього ж ресторану за попередній наявний місяць
- Враховано лише доставлені замовлення, вартість доставки в дохід ресторану не входить
- Для першого місяця порівнювати немає з чим, тому там `NULL`

**Приклад виводу:**

| restaurant | month | orders | revenue | previous_revenue | growth_percent |
|---|---|---|---|---|---|
| Піца Подільська | 2026-10-01 | 11 | 6674.00 | NULL | NULL |
| Піца Подільська | 2026-11-01 | 7 | 4778.00 | 6674.00 | -28.4 |
| Піца Подільська | 2026-12-01 | 4 | 2650.00 | 4778.00 | -44.5 |
| Суші на Лук'янівці | 2026-10-01 | 8 | 4930.00 | NULL | NULL |
| Суші на Лук'янівці | 2026-11-01 | 6 | 3460.00 | 4930.00 | -29.8 |
| Суші на Лук'янівці | 2026-12-01 | 5 | 3175.00 | 3460.00 | -8.2 |
| Бургерна «Вогонь» | 2026-10-01 | 6 | 4485.00 | NULL | NULL |
| Бургерна «Вогонь» | 2026-11-01 | 9 | 6335.00 | 4485.00 | 41.2 |
| Бургерна «Вогонь» | 2026-12-01 | 2 | 1510.00 | 6335.00 | -76.2 |

Демо-дані закінчуються в середині грудня, тому грудневе падіння пояснюється неповним місяцем.

## Запит 2: Найприбутковіші страви кожного ресторану

**Бізнес-питання:** Які страви приносять кожному ресторану найбільше грошей?

```sql
WITH dish_sales AS (
    SELECT r.restaurant_id,
           r.name AS restaurant,
           d.dish_id,
           d.name AS dish,
           SUM(oi.quantity) AS portions,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM order_item oi
    JOIN orders o ON o.order_id = oi.order_id
    JOIN dish d ON d.dish_id = oi.dish_id
    JOIN restaurant r ON r.restaurant_id = d.restaurant_id
    WHERE o.status = 'delivered'
    GROUP BY r.restaurant_id, r.name, d.dish_id, d.name
),
ranked AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY restaurant_id
               ORDER BY revenue DESC, dish_id
           ) AS place
    FROM dish_sales
)
SELECT restaurant, place, dish, portions, revenue
FROM ranked
WHERE place <= :top
ORDER BY restaurant_id, place
```

**Пояснення:**

- CTE `dish_sales` рахує порції та дохід за кожною стравою
- `ROW_NUMBER` нумерує страви окремо в кожному ресторані (`PARTITION BY restaurant_id`)
- Віконну функцію не можна писати у `WHERE`, тому номер рахується в CTE `ranked`, а фільтр стоїть у зовнішньому запиті
- `dish_id` у сортуванні робить порядок однозначним, якщо дохід однаковий
- Параметр `:top` задає кількість місць

**Приклад виводу:**

| restaurant | place | dish | portions | revenue |
|---|---|---|---|---|
| Піца Подільська | 1 | Чотири сири | 20 | 5180.00 |
| Піца Подільська | 2 | Пепероні | 20 | 4580.00 |
| Піца Подільська | 3 | Маргарита | 13 | 2457.00 |
| Суші на Лук'янівці | 1 | Каліфорнія | 20 | 4900.00 |
| Суші на Лук'янівці | 2 | Філадельфія | 11 | 3135.00 |
| Суші на Лук'янівці | 3 | Рол з огірком | 20 | 2200.00 |
| Бургерна «Вогонь» | 1 | Бургер з грибами | 23 | 4715.00 |
| Бургерна «Вогонь» | 2 | Подвійний чизбургер | 18 | 4230.00 |
| Бургерна «Вогонь» | 3 | Класичний бургер | 16 | 2800.00 |

У таблиці `top = 3`.

## Запит 3: Швидкість доставки кур'єрів

**Бізнес-питання:** Хто з кур'єрів доставляє швидше і скільки триває найдовша доставка?

```sql
SELECT c.courier_id,
       c.full_name AS courier,
       COUNT(*) AS deliveries,
       ROUND(AVG(EXTRACT(EPOCH FROM finish.changed_at - start.changed_at)) / 60, 1) AS avg_minutes,
       ROUND(MAX(EXTRACT(EPOCH FROM finish.changed_at - start.changed_at)) / 60, 1) AS max_minutes
FROM courier c
JOIN orders o ON o.courier_id = c.courier_id
JOIN order_status_history start ON start.order_id = o.order_id AND start.status = 'delivering'
JOIN order_status_history finish ON finish.order_id = o.order_id AND finish.status = 'delivered'
GROUP BY c.courier_id, c.full_name
HAVING COUNT(*) >= :min_deliveries
ORDER BY avg_minutes, c.courier_id
```

**Пояснення:**

- Історія статусів з'єднується двічі: початок доставки та її завершення
- `EXTRACT(EPOCH ...)` перетворює різницю в секунди, ділення на 60 дає хвилини
- `HAVING` прибирає кур'єрів, у яких замало доставок для висновків
- Параметр `:min_deliveries` задає цю межу

**Приклад виводу:**

| courier_id | courier | deliveries | avg_minutes | max_minutes |
|---|---|---|---|---|
| 1 | Максим Руденко | 17 | 20.2 | 30.0 |
| 2 | Юлія Савчук | 24 | 25.5 | 34.0 |
| 3 | Денис Поліщук | 17 | 32.8 | 40.0 |

У таблиці `min_deliveries = 1`.
