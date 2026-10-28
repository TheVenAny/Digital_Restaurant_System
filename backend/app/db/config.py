import os

from sqlalchemy import Engine, create_engine


def get_database_url() -> str:
    """Return the configured PostgreSQL connection URL for the application."""
    return os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://restaurant:restaurant@localhost:5432/restaurant",
    )


database_url = get_database_url()


def get_engine() -> Engine:
    """Build and configure the SQLAlchemy engine used by the app and worker."""
    return create_engine(
        database_url,
        pool_pre_ping=True,
        future=True,
    )
