import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://connected:connected@localhost:5432/connected_it_learning",
)
