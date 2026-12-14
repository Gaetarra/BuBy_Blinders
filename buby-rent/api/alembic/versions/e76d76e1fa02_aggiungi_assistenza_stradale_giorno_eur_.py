"""aggiungi assistenza_stradale_giorno_eur a tariffe

Revision ID: e76d76e1fa02
Revises: ecfd7ad46043
Create Date: 2026-12-13 14:45:49.599227

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e76d76e1fa02"
down_revision: Union[str, Sequence[str], None] = "ecfd7ad46043"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Il constraint uq_prenotazione_extra e gia creato inline in ecfd7ad46043.
    op.add_column(
        "tariffe",
        sa.Column("assistenza_stradale_giorno_eur", sa.Numeric(precision=8, scale=2), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("tariffe", "assistenza_stradale_giorno_eur")
