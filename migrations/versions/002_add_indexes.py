from alembic import op

revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_address_customer_id", "address", ["customer_id"], unique=False)
    op.create_index("ix_dish_category_id", "dish", ["category_id"], unique=False)
    op.create_index(
        "ix_orders_customer_id_created_at", "orders", ["customer_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_orders_restaurant_id_created_at",
        "orders",
        ["restaurant_id", "created_at"],
        unique=False,
    )
    op.create_index("ix_order_item_dish_id", "order_item", ["dish_id"], unique=False)
    op.create_index(
        "ix_order_status_history_order_id", "order_status_history", ["order_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_order_status_history_order_id", table_name="order_status_history")
    op.drop_index("ix_order_item_dish_id", table_name="order_item")
    op.drop_index("ix_orders_restaurant_id_created_at", table_name="orders")
    op.drop_index("ix_orders_customer_id_created_at", table_name="orders")
    op.drop_index("ix_dish_category_id", table_name="dish")
    op.drop_index("ix_address_customer_id", table_name="address")
