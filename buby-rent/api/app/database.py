from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False)

# Letture su replica PostgreSQL (Sprint 1 roadmap scalabilità): dashboard e
# analytics usano ``get_db_read`` per non scaricare il master. Se
# DATABASE_READ_URL non è configurata (sviluppo, test) le letture usano lo
# stesso engine delle scritture e il comportamento è identico al passato.
# ATTENZIONE: le scritture e ``SELECT ... FOR UPDATE`` (availability.py)
# restano sempre su ``engine``/``SessionLocal`` (primario).
if settings.database_read_url and settings.database_read_url != settings.database_url:
    engine_read = create_engine(settings.database_read_url, pool_pre_ping=True)
    SessionLocalRead = sessionmaker(bind=engine_read, autoflush=False)
else:
    engine_read = engine
    SessionLocalRead = SessionLocal


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_read():
    """Sessione di sola lettura (replica se configurata, altrimenti primario)."""
    db = SessionLocalRead()
    try:
        yield db
    finally:
        db.close()