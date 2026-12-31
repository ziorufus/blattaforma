import fcntl

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import BASE_DIR, settings

engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False},
)


@event.listens_for(engine, "connect")
def _enable_foreign_keys(dbapi_connection, _record) -> None:
    # SQLite ignora le chiavi esterne (e gli ON DELETE) se non lo si chiede
    # esplicitamente su ogni connessione.
    dbapi_connection.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def upgrade_database() -> None:
    """Porta lo schema all'ultima migrazione Alembic (backend/migrations). Il
    file lock serializza i worker uvicorn che si avviano in parallelo."""
    with open(BASE_DIR / "migrations.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        command.upgrade(Config(BASE_DIR / "alembic.ini"), "head")
