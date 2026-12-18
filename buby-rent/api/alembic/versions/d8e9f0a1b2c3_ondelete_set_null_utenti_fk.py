"""Rende nullable con ON DELETE SET NULL le FK verso utenti su audit/foto/note/ML.

Corregge un ForeignKeyViolation su PostgreSQL 16 durante la cancellazione
dell'account cliente (``DELETE /auth/me``, GDPR art. 17) e l'eliminazione di
utenti da parte dell'admin (``DELETE /admin/utenti/{id}``): i log di audit
(``access_log``) e le foto di danni/ispezioni devono sopravvivere alla
rimozione dell'account senza bloccare la transazione.

Revision ID: d8e9f0a1b2c3
Revises: c7d8e9f0a1b2
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d8e9f0a1b2c3"
down_revision: Union[str, Sequence[str], None] = "c7d8e9f0a1b2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _aggiorna_fk_sqlite(tabella: str, colonna: str, nullable: bool, ondelete: str | None) -> None:
    bind = op.get_bind()
    ispettore = sa.inspect(bind)
    fk_trovate = [
        fk for fk in ispettore.get_foreign_keys(tabella) if fk["constrained_columns"] == [colonna]
    ]
    naming_convention = {"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}
    with op.batch_alter_table(
        tabella, recreate="always", naming_convention=naming_convention
    ) as batch_op:
        batch_op.alter_column(colonna, existing_type=sa.Integer(), nullable=nullable)
        for fk in fk_trovate:
            nome = fk.get("name") or f"fk_{tabella}_{colonna}_utenti"
            batch_op.drop_constraint(nome, type_="foreignkey")
        batch_op.create_foreign_key(
            f"fk_{tabella}_{colonna}_utenti",
            "utenti",
            [colonna],
            ["id"],
            ondelete=ondelete,
        )


def upgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute("ALTER TABLE access_log ALTER COLUMN utente_id DROP NOT NULL")
        op.execute("ALTER TABLE access_log DROP CONSTRAINT fk_access_log_utente")
        op.execute(
            "ALTER TABLE access_log ADD CONSTRAINT fk_access_log_utente "
            "FOREIGN KEY (utente_id) REFERENCES utenti (id) ON DELETE SET NULL"
        )

        op.execute("ALTER TABLE foto ALTER COLUMN caricata_da_id DROP NOT NULL")
        op.execute("ALTER TABLE foto DROP CONSTRAINT foto_caricata_da_id_fkey")
        op.execute(
            "ALTER TABLE foto ADD CONSTRAINT foto_caricata_da_id_fkey "
            "FOREIGN KEY (caricata_da_id) REFERENCES utenti (id) ON DELETE SET NULL"
        )

        op.execute(
            "ALTER TABLE comunicazioni_interne DROP CONSTRAINT comunicazioni_interne_assegnato_a_id_fkey"
        )
        op.execute(
            "ALTER TABLE comunicazioni_interne ADD CONSTRAINT comunicazioni_interne_assegnato_a_id_fkey "
            "FOREIGN KEY (assegnato_a_id) REFERENCES utenti (id) ON DELETE SET NULL"
        )

        op.execute(
            "ALTER TABLE classificazioni_segnalazione DROP CONSTRAINT classificazioni_segnalazione_validato_da_fkey"
        )
        op.execute(
            "ALTER TABLE classificazioni_segnalazione ADD CONSTRAINT classificazioni_segnalazione_validato_da_fkey "
            "FOREIGN KEY (validato_da) REFERENCES utenti (id) ON DELETE SET NULL"
        )
        return

    _aggiorna_fk_sqlite("access_log", "utente_id", nullable=True, ondelete="SET NULL")
    _aggiorna_fk_sqlite("foto", "caricata_da_id", nullable=True, ondelete="SET NULL")
    _aggiorna_fk_sqlite("comunicazioni_interne", "assegnato_a_id", nullable=True, ondelete="SET NULL")
    _aggiorna_fk_sqlite("classificazioni_segnalazione", "validato_da", nullable=True, ondelete="SET NULL")


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect == "postgresql":
        op.execute(
            "ALTER TABLE classificazioni_segnalazione DROP CONSTRAINT classificazioni_segnalazione_validato_da_fkey"
        )
        op.execute(
            "ALTER TABLE classificazioni_segnalazione ADD CONSTRAINT classificazioni_segnalazione_validato_da_fkey "
            "FOREIGN KEY (validato_da) REFERENCES utenti (id)"
        )

        op.execute(
            "ALTER TABLE comunicazioni_interne DROP CONSTRAINT comunicazioni_interne_assegnato_a_id_fkey"
        )
        op.execute(
            "ALTER TABLE comunicazioni_interne ADD CONSTRAINT comunicazioni_interne_assegnato_a_id_fkey "
            "FOREIGN KEY (assegnato_a_id) REFERENCES utenti (id)"
        )

        op.execute("ALTER TABLE foto DROP CONSTRAINT foto_caricata_da_id_fkey")
        op.execute("DELETE FROM foto WHERE caricata_da_id IS NULL")
        op.execute("ALTER TABLE foto ALTER COLUMN caricata_da_id SET NOT NULL")
        op.execute(
            "ALTER TABLE foto ADD CONSTRAINT foto_caricata_da_id_fkey "
            "FOREIGN KEY (caricata_da_id) REFERENCES utenti (id)"
        )

        op.execute("ALTER TABLE access_log DROP CONSTRAINT fk_access_log_utente")
        op.execute("DELETE FROM access_log WHERE utente_id IS NULL")
        op.execute("ALTER TABLE access_log ALTER COLUMN utente_id SET NOT NULL")
        op.execute(
            "ALTER TABLE access_log ADD CONSTRAINT fk_access_log_utente "
            "FOREIGN KEY (utente_id) REFERENCES utenti (id)"
        )
        return

    _aggiorna_fk_sqlite("classificazioni_segnalazione", "validato_da", nullable=True, ondelete=None)
    _aggiorna_fk_sqlite("comunicazioni_interne", "assegnato_a_id", nullable=True, ondelete=None)
    _aggiorna_fk_sqlite("foto", "caricata_da_id", nullable=False, ondelete=None)
    _aggiorna_fk_sqlite("access_log", "utente_id", nullable=False, ondelete=None)
