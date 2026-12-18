import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://food:food_password@localhost:5433/food_delivery",
)
