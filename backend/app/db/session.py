from collections.abc import Generator

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from .base import Base
from .config import get_engine

engine: Engine = get_engine()
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=Session,
)


def init_db() -> None:
    """Create all mapped tables using the configured engine."""
    from app.domain import locations as _location_models
    from app.domain import menu as _menu_models
    from app.domain.orders import models as _order_models
    from app.domain.orders import webhooks as _payment_webhook_models
    from app.events import models as _event_models

    _ = (_event_models, _location_models, _menu_models, _order_models, _payment_webhook_models)
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session and ensure it is closed after use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
