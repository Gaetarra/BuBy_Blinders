"""Aggiunge tariffe DAI e opzioni al noleggio.

Revision ID: 0006
Revises: 0005
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006"
down_revision: Union[str, Sequence[str], None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("veicoli", sa.Column("codice_tariffa", sa.String(length=20), nullable=True))
    op.add_column(
        "prenotazioni",
        sa.Column(
            "assistenza_stradale",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "prenotazioni",
        sa.Column(
            "km_illimitati",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.create_table(
        "tariffe",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codice_tariffa", sa.String(length=20), nullable=False),
        sa.Column("tipo_veicolo", sa.String(length=20), nullable=False),
        sa.Column("categoria_tariffaria", sa.String(length=100), nullable=False),
        sa.Column("sede", sa.String(length=100), server_default="", nullable=False),
        sa.Column(
            "supplemento_km_illimitati_giorno_eur", sa.Numeric(precision=8, scale=2), nullable=True
        ),
        sa.Column("valido_dal", sa.Date(), nullable=False),
        sa.Column("valido_al", sa.Date(), nullable=False),
        sa.Column("attiva", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "codice_tariffa",
            "tipo_veicolo",
            "categoria_tariffaria",
            "sede",
            "valido_dal",
            "valido_al",
        ),
    )
    op.create_index("ix_tariffe_codice_tariffa", "tariffe", ["codice_tariffa"])


def downgrade() -> None:
    op.drop_index("ix_tariffe_codice_tariffa", table_name="tariffe")
    op.drop_table("tariffe")
    op.drop_column("prenotazioni", "km_illimitati")
    op.drop_column("prenotazioni", "assistenza_stradale")
    op.drop_column("veicoli", "codice_tariffa")
