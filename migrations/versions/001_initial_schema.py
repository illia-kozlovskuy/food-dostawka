import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "category",
        sa.Column("category_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("category_id", name=op.f("pk_category")),
        sa.UniqueConstraint("name", name=op.f("uq_category_name")),
    )
    op.create_table(
        "courier",
        sa.Column("courier_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("phone", sa.String(length=13), nullable=False),
        sa.Column(
            "status",
            sa.Enum("free", "busy", "offline", name="courier_status"),
            server_default="free",
            nullable=False,
        ),
        sa.CheckConstraint("phone ~ '^\\+380[0-9]{9}$'", name=op.f("ck_courier_phone_format")),
        sa.PrimaryKeyConstraint("courier_id", name=op.f("pk_courier")),
        sa.UniqueConstraint("phone", name=op.f("uq_courier_phone")),
    )
    op.create_table(
        "customer",
        sa.Column("customer_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("phone", sa.String(length=13), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("deleted_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("phone ~ '^\\+380[0-9]{9}$'", name=op.f("ck_customer_phone_format")),
        sa.PrimaryKeyConstraint("customer_id", name=op.f("pk_customer")),
    )
    op.create_index(
        "uq_customer_active_phone",
        "customer",
        ["phone"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.create_table(
        "restaurant",
        sa.Column("restaurant_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("min_order_amount", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("delivery_fee", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.CheckConstraint("delivery_fee >= 0", name=op.f("ck_restaurant_delivery_fee")),
        sa.CheckConstraint("min_order_amount >= 0", name=op.f("ck_restaurant_min_order_amount")),
        sa.PrimaryKeyConstraint("restaurant_id", name=op.f("pk_restaurant")),
        sa.UniqueConstraint("name", name=op.f("uq_restaurant_name")),
    )
    op.create_table(
        "address",
        sa.Column("address_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("street", sa.String(length=100), nullable=False),
        sa.Column("building", sa.String(length=10), nullable=False),
        sa.Column("apartment", sa.String(length=10), nullable=True),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customer.customer_id"],
            name=op.f("fk_address_customer_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("address_id", name=op.f("pk_address")),
    )
    op.create_table(
        "dish",
        sa.Column("dish_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("restaurant_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("price", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("portions_left", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.CheckConstraint("portions_left >= 0", name=op.f("ck_dish_portions_left")),
        sa.CheckConstraint("price > 0", name=op.f("ck_dish_price")),
        sa.ForeignKeyConstraint(
            ["category_id"], ["category.category_id"], name=op.f("fk_dish_category_id")
        ),
        sa.ForeignKeyConstraint(
            ["restaurant_id"], ["restaurant.restaurant_id"], name=op.f("fk_dish_restaurant_id")
        ),
        sa.PrimaryKeyConstraint("dish_id", name=op.f("pk_dish")),
        sa.UniqueConstraint("restaurant_id", "name", name=op.f("uq_dish_restaurant_id_name")),
    )
    op.create_table(
        "orders",
        sa.Column("order_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("restaurant_id", sa.Integer(), nullable=False),
        sa.Column("courier_id", sa.Integer(), nullable=True),
        sa.Column("delivery_address", sa.String(length=200), nullable=False),
        sa.Column("delivery_fee", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column(
            "status",
            sa.Enum("new", "cooking", "delivering", "delivered", "cancelled", name="order_status"),
            server_default="new",
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "status NOT IN ('delivering', 'delivered') OR courier_id IS NOT NULL",
            name=op.f("ck_orders_courier_required"),
        ),
        sa.CheckConstraint("delivery_fee >= 0", name=op.f("ck_orders_delivery_fee")),
        sa.ForeignKeyConstraint(
            ["courier_id"], ["courier.courier_id"], name=op.f("fk_orders_courier_id")
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"], ["customer.customer_id"], name=op.f("fk_orders_customer_id")
        ),
        sa.ForeignKeyConstraint(
            ["restaurant_id"], ["restaurant.restaurant_id"], name=op.f("fk_orders_restaurant_id")
        ),
        sa.PrimaryKeyConstraint("order_id", name=op.f("pk_orders")),
    )
    op.create_index(
        "uq_orders_courier_delivering",
        "orders",
        ["courier_id"],
        unique=True,
        postgresql_where=sa.text("status = 'delivering'"),
    )
    op.create_table(
        "order_item",
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("dish_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.SmallInteger(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_order_item_quantity")),
        sa.CheckConstraint("unit_price > 0", name=op.f("ck_order_item_unit_price")),
        sa.ForeignKeyConstraint(["dish_id"], ["dish.dish_id"], name=op.f("fk_order_item_dish_id")),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.order_id"],
            name=op.f("fk_order_item_order_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("order_id", "dish_id", name=op.f("pk_order_item")),
    )
    op.create_table(
        "order_status_history",
        sa.Column("history_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("new", "cooking", "delivering", "delivered", "cancelled", name="order_status"),
            nullable=False,
        ),
        sa.Column("changed_at", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.order_id"],
            name=op.f("fk_order_status_history_order_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("history_id", name=op.f("pk_order_status_history")),
    )
    op.create_table(
        "payment",
        sa.Column("payment_id", sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("method", sa.Enum("card", "cash", name="payment_method"), nullable=False),
        sa.Column(
            "status",
            sa.Enum("pending", "paid", "refunded", "cancelled", name="payment_status"),
            nullable=False,
        ),
        sa.Column("paid_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "(status IN ('paid', 'refunded')) = (paid_at IS NOT NULL)",
            name=op.f("ck_payment_paid_at"),
        ),
        sa.CheckConstraint("amount > 0", name=op.f("ck_payment_amount")),
        sa.ForeignKeyConstraint(
            ["order_id"], ["orders.order_id"], name=op.f("fk_payment_order_id"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("payment_id", name=op.f("pk_payment")),
        sa.UniqueConstraint("order_id", name=op.f("uq_payment_order_id")),
    )


def downgrade() -> None:
    op.drop_table("payment")
    op.drop_table("order_status_history")
    op.drop_table("order_item")
    op.drop_index(
        "uq_orders_courier_delivering",
        table_name="orders",
        postgresql_where=sa.text("status = 'delivering'"),
    )
    op.drop_table("orders")
    op.drop_table("dish")
    op.drop_table("address")
    op.drop_table("restaurant")
    op.drop_index(
        "uq_customer_active_phone",
        table_name="customer",
        postgresql_where=sa.text("deleted_at IS NULL"),
    )
    op.drop_table("customer")
    op.drop_table("courier")
    op.drop_table("category")
    op.execute("DROP TYPE payment_status")
    op.execute("DROP TYPE payment_method")
    op.execute("DROP TYPE order_status")
    op.execute("DROP TYPE courier_status")
