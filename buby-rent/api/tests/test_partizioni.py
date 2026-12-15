"""Sprint 2 (roadmap scalabilità): job partizioni access_log.

Su SQLite (ambiente dei test) il partizionamento non esiste: il job deve
essere un no-op che restituisce 0 senza errori. Il comportamento PostgreSQL
(partizioni mensili, DEFAULT di sicurezza) è verificato a mano su PG reale.
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.services.partizioni import assecura_partizioni_access_log


def test_partizioni_noop_su_sqlite():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    sessione = sessionmaker(bind=engine)
    with sessione() as db:
        assert assecura_partizioni_access_log(db) == 0
    engine.dispose()