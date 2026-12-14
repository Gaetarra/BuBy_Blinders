"""default assistenza_stradale_giorno_eur 15 euro

Revision ID: 4bec486af03a
Revises: b7e0948ff9dd
Create Date: 2026-12-14 16:45:26.497389

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4bec486af03a"
down_revision: Union[str, Sequence[str], None] = "b7e0948ff9dd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Backfill: le tariffe importate prima del default restano NULL
    op.execute(
        "UPDATE tariffe SET assistenza_stradale_giorno_eur = 15.00 "
        "WHERE assistenza_stradale_giorno_eur IS NULL"
    )
    with op.batch_alter_table("tariffe") as batch_op:
        batch_op.alter_column(
            "assistenza_stradale_giorno_eur",
            existing_type=sa.Numeric(precision=8, scale=2),
            server_default="15.00",
        )


def downgrade() -> None:
    with op.batch_alter_table("tariffe") as batch_op:
        batch_op.alter_column(
            "assistenza_stradale_giorno_eur",
            existing_type=sa.Numeric(precision=8, scale=2),
            server_default=None,
        )
