import os


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


DATABASE_URL = require_env("DATABASE_URL")
SESSION_SECRET = require_env("SESSION_SECRET")
