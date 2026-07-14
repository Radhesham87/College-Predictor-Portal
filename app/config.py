import os


class Settings:
    APP_NAME = "College Predictor Portal"
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-me-in-production-please")
    ACCESS_TOKEN_EXPIRE_MINUTES = int(os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "720"))
    ALGORITHM = "HS256"

    # SQLite by default (zero-config). Set DATABASE_URL to a Postgres URL to switch.
    DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./portal.db")

    # First admin, auto-created on startup if no admin exists
    ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@example.com")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")

    # New users need admin approval before they can log in
    REQUIRE_ADMIN_APPROVAL = os.environ.get("REQUIRE_ADMIN_APPROVAL", "true").lower() == "true"

    # Prediction defaults (admin-configurable at runtime)
    DEFAULT_SAFE_MARGIN = float(os.environ.get("DEFAULT_SAFE_MARGIN", "25"))
    DEFAULT_DREAM_BUFFER = float(os.environ.get("DEFAULT_DREAM_BUFFER", "15"))


settings = Settings()
