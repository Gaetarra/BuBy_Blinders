"""colonna email_verificata_il su utenti (verifica email, backlog §9.6)

Aggiunta additiva: la data di verifica dell'indirizzo email del cliente
(alla registrazione parte un link via coda email; token in Redis con TTL).

Revision ID: f6a7b8c9d0e1
Revises: e5f6a7b8c9d0
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'f6a7b8c9d0e1'
down_revision: Union[str, Sequence[str], None] = 'e5f6a7b8c9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Aggiunge la colonna email_verificata_il (nullable)."""
    op.add_column('utenti', sa.Column('email_verificata_il', sa.DateTime(), nullable=True))


def downgrade() -> None:
    """Rimuove la colonna."""
    op.drop_column('utenti', 'email_verificata_il')