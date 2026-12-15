"""link segnalazioni ↔ foto (tabella association)

Backlog: upload foto nel wizard segnalazioni. Il cliente carica le foto con
``POST /foto`` e le allega alla segnalazione tramite ``foto_ids``; la tabella
``segnalazione_foto`` (molti-a-molti, cascade) conserva il link.

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e5f6a7b8c9d0'
down_revision: Union[str, Sequence[str], None] = 'd4e5f6a7b8c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Crea la tabella association segnalazione_foto."""
    op.create_table(
        'segnalazione_foto',
        sa.Column('segnalazione_id', sa.Integer(), nullable=False),
        sa.Column('foto_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['segnalazione_id'], ['segnalazioni.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['foto_id'], ['foto.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('segnalazione_id', 'foto_id'),
    )
    op.create_index(
        op.f('ix_segnalazione_foto_foto_id'),
        'segnalazione_foto',
        ['foto_id'],
        unique=False,
    )


def downgrade() -> None:
    """Rimuove la tabella association."""
    op.drop_index(op.f('ix_segnalazione_foto_foto_id'), table_name='segnalazione_foto')
    op.drop_table('segnalazione_foto')