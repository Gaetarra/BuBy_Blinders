"""partiziona access_log per mese (solo PostgreSQL)

Sprint 2 roadmap scalabilità: ``access_log`` diventa partizionata a range
mensile su ``creato_il`` (PK composita ``(id, creato_il)``), con partizioni
per ogni mese presente nei dati, mese corrente, mese successivo e una
partizione ``access_log_default`` di sicurezza. Il worker crea poi le
partizioni future (vedi ``services/partizioni.py``).

Divergenza documentata: i modelli SQLAlchemy tengono ``id`` come PK singola
(per l'autoincremento su SQLite); su PostgreSQL la PK reale è ``(id, creato_il)``
come richiede il partizionamento. ``test_migrazioni.py`` confronta contro
SQLite, quindi resta verde.

Su SQLite (ambiente dei test) la migrazione è un no-op: il partizionamento
non esiste e la tabella non cambia.

Revision ID: d4e5f6a7b8c9
Revises: c3f8a1d2e4b7
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, Sequence[str], None] = 'c3f8a1d2e4b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_COLONNE = """
        id integer NOT NULL,
        utente_id integer NOT NULL,
        ruolo varchar(20) NOT NULL,
        azione varchar(50) NOT NULL,
        oggetto varchar(120),
        dettaglio varchar(255),
        ip varchar(45),
        user_agent varchar(255),
        creato_il timestamp NOT NULL"""


def upgrade() -> None:
    """Ricostruisce access_log come tabella partizionata (solo PostgreSQL)."""
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute(
        "CREATE TABLE access_log_new (" + _COLONNE + ","
        " CONSTRAINT pk_access_log PRIMARY KEY (id, creato_il),"
        " CONSTRAINT fk_access_log_utente FOREIGN KEY (utente_id) REFERENCES utenti (id)"
        ") PARTITION BY RANGE (creato_il)"
    )
    # Partizioni mensili: tutti i mesi presenti nei dati, mese corrente,
    # mese successivo e una DEFAULT per i mesi futuri non ancora creati.
    op.execute(
        """
        DO $$
        DECLARE mese date; min_mese date; max_mese date;
        BEGIN
          SELECT date_trunc('month', min(creato_il))::date,
                 date_trunc('month', coalesce(max(creato_il), now()))::date
            INTO min_mese, max_mese FROM access_log;
          IF min_mese IS NULL THEN
            min_mese := date_trunc('month', now())::date;
          END IF;
          mese := least(min_mese, date_trunc('month', now())::date);
          WHILE mese <= greatest(max_mese, date_trunc('month', now() + interval '1 month')::date) LOOP
            EXECUTE format(
              'CREATE TABLE IF NOT EXISTS access_log_%s PARTITION OF access_log_new '
              'FOR VALUES FROM (%L) TO (%L)',
              to_char(mese, 'YYYYMM'), mese, mese + interval '1 month');
            mese := mese + interval '1 month';
          END LOOP;
          EXECUTE 'CREATE TABLE IF NOT EXISTS access_log_default PARTITION OF access_log_new DEFAULT';
        END $$;
        """
    )
    op.execute(
        "INSERT INTO access_log_new "
        "SELECT id, utente_id, ruolo, azione, oggetto, dettaglio, ip, user_agent, creato_il "
        "FROM access_log"
    )
    op.execute("DROP TABLE access_log")
    op.execute("ALTER TABLE access_log_new RENAME TO access_log")
    op.execute("CREATE INDEX IF NOT EXISTS ix_access_log_utente_id ON access_log (utente_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_access_log_azione ON access_log (azione)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_access_log_creato_il ON access_log (creato_il)")
    op.execute("CREATE SEQUENCE IF NOT EXISTS access_log_id_seq")
    op.execute("ALTER TABLE access_log ALTER COLUMN id SET DEFAULT nextval('access_log_id_seq')")
    op.execute("ALTER SEQUENCE access_log_id_seq OWNED BY access_log.id")
    op.execute(
        "SELECT setval('access_log_id_seq', coalesce((SELECT max(id) FROM access_log), 0) + 1, false)"
    )


def downgrade() -> None:
    """Torna a una tabella singola non partizionata (solo PostgreSQL)."""
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute(
        "CREATE TABLE access_log_old (" + _COLONNE + ","
        " CONSTRAINT pk_access_log_old PRIMARY KEY (id),"
        " CONSTRAINT fk_access_log_utente_old FOREIGN KEY (utente_id) REFERENCES utenti (id)"
        ")"
    )
    op.execute(
        "INSERT INTO access_log_old "
        "SELECT id, utente_id, ruolo, azione, oggetto, dettaglio, ip, user_agent, creato_il "
        "FROM access_log"
    )
    op.execute("DROP TABLE access_log")  # trascina con sé tutte le partizioni
    op.execute("ALTER TABLE access_log_old RENAME TO access_log")
    op.execute("CREATE INDEX IF NOT EXISTS ix_access_log_utente_id ON access_log (utente_id)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_access_log_azione ON access_log (azione)")
    op.execute("CREATE INDEX IF NOT EXISTS ix_access_log_creato_il ON access_log (creato_il)")
    op.execute("CREATE SEQUENCE IF NOT EXISTS access_log_id_seq")
    op.execute("ALTER TABLE access_log ALTER COLUMN id SET DEFAULT nextval('access_log_id_seq')")
    op.execute("ALTER SEQUENCE access_log_id_seq OWNED BY access_log.id")
    op.execute(
        "SELECT setval('access_log_id_seq', coalesce((SELECT max(id) FROM access_log), 0) + 1, false)"
    )