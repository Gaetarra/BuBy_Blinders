"""MFA TOTP su utenti (backlog §9.7)

Colonne additive: mfa_secret (cifrata a livello applicativo), mfa_attiva e
mfa_recovery (hash bcrypt dei recovery code, JSON). Solo PostgreSQL e SQLite
seguono lo stesso DDL additivo.

Revision ID: c7d8e9f0a1b2
Revises: f6a7b8c9d0e1
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c7d8e9f0a1b2'
down_revision: Union[str, Sequence[str], None] = 'f6a7b8c9d0e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Aggiunge le colonne MFA."""
    op.add_column('utenti', sa.Column('mfa_secret', sa.Text(), nullable=True))
    op.add_column(
        'utenti',
        sa.Column('mfa_attiva', sa.Boolean(), server_default=sa.text('false'), nullable=False),
    )
    op.add_column('utenti', sa.Column('mfa_recovery', sa.Text(), nullable=True))


def downgrade() -> None:
    """Rimuove le colonne MFA."""
    op.drop_column('utenti', 'mfa_recovery')
    op.drop_column('utenti', 'mfa_attiva')
    op.drop_column('utenti', 'mfa_secret')