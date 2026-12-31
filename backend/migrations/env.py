from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from app import models  # noqa: F401  (registra le tabelle core in Base.metadata)
from app.config import settings
from app.database import Base
from app.module_loader import discover_modules

# Registra anche le tabelle dei moduli, altrimenti --autogenerate le
# considererebbe da eliminare.
discover_modules()

# Non si usa l'engine dell'app perché attiva le chiavi esterne: quando Alembic
# ricrea una tabella, il DROP della vecchia cancellerebbe a cascata le righe
# collegate. In SQLite sono spente di default su ogni nuova connessione.
engine = create_engine(settings.database_url, poolclass=NullPool)

# Niente modalità offline (--sql): la migrazione iniziale ispeziona il database.
with engine.connect() as connection:
    # render_as_batch: SQLite non sa modificare vincoli e colonne con
    # ALTER TABLE, Alembic deve ricreare la tabella.
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()
