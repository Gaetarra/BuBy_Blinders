"""full-text search segnalazioni (tsvector + GIN, solo PostgreSQL)

Sprint 4 roadmap scalabilità: colonna generata ``testo_tsv`` con
``to_tsvector('italian', testo)`` e indice GIN su ``segnalazioni``.
Su SQLite (ambiente dei test) la colonna non viene creata: il router usa
un fallback ``ILIKE`` quando il backend non è PostgreSQL.

Nota: ``Segnalazione.testo`` è testo libero NON cifrato (vedi AGENTS.md §5.9);
l'indice full-text dipende da questa scelta e va ricontattata se un giorno
il campo venisse cifrato.

Revision ID: c3f8a1d2e4b7
Revises: 93395972d549
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c3f8a1d2e4b7'
down_revision: Union[str, Sequence[str], None] = '93395972d549'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Crea tsvector generato + indice GIN solo su PostgreSQL."""
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(
        "ALTER TABLE segnalazioni ADD COLUMN testo_tsv tsvector "
        "GENERATED ALWAYS AS (to_tsvector('italian', coalesce(testo, ''))) STORED"
    )
    op.execute(
        "CREATE INDEX ix_segnalazioni_testo_tsv ON segnalazioni USING GIN (testo_tsv)"
    )


def downgrade() -> None:
    """Rimuove indice e colonna generata."""
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute("DROP INDEX IF EXISTS ix_segnalazioni_testo_tsv")
    op.execute("ALTER TABLE segnalazioni DROP COLUMN IF EXISTS testo_tsv")