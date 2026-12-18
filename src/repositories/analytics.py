from sqlalchemy import text
from sqlalchemy.orm import Session

MONTHLY_REVENUE = text("""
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
""")

TOP_DISHES = text("""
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
""")

COURIER_SPEED = text("""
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
""")


def monthly_revenue(session: Session):
    return session.execute(MONTHLY_REVENUE).mappings().all()


def top_dishes(session: Session, top: int = 3):
    return session.execute(TOP_DISHES, {"top": top}).mappings().all()


def courier_speed(session: Session, min_deliveries: int = 1):
    return session.execute(COURIER_SPEED, {"min_deliveries": min_deliveries}).mappings().all()
