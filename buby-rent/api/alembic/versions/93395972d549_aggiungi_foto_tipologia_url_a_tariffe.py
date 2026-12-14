"""aggiungi foto_tipologia_url a tariffe

Revision ID: 93395972d549
Revises: 4bec486af03a
Create Date: 2026-12-14 22:30:29.458029

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "93395972d549"
down_revision: Union[str, Sequence[str], None] = "4bec486af03a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # NB: il constraint uq_prenotazione_extra esiste gia (creato in ecfd7ad46043):
    # l'autogenerate lo rileva come falso positivo, qui lo ignoriamo.
    op.add_column(
        "tariffe",
        sa.Column("foto_tipologia_url", sa.String(length=500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tariffe", "foto_tipologia_url")
