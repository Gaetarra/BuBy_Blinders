"""Le migrazioni Alembic devono restare allineate ai modelli SQLAlchemy."""

from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

from app import models  # noqa: F401
from app.database import Base

API_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture
def alembic_cfg(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migrazioni.db'}"
    # env.py legge l'URL da app.config.settings
    monkeypatch.setattr("app.config.settings.database_url", url)
    cfg = Config(str(API_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    return cfg, url


def test_una_sola_testa(alembic_cfg):
    cfg, _ = alembic_cfg
    assert len(ScriptDirectory.from_config(cfg).get_heads()) == 1


def test_upgrade_head_crea_tutte_le_tabelle(alembic_cfg):
    cfg, url = alembic_cfg
    command.upgrade(cfg, "head")
    tabelle = set(inspect(create_engine(url)).get_table_names())
    assert set(Base.metadata.tables) <= tabelle
    assert "alembic_version" in tabelle


def test_migrazioni_allineate_ai_modelli(alembic_cfg):
    """Se questo test fallisce hai modificato un modello senza creare la migrazione:
    alembic revision --autogenerate -m "descrizione"
    """
    cfg, url = alembic_cfg
    command.upgrade(cfg, "head")
    with create_engine(url).connect() as conn:
        contesto = MigrationContext.configure(conn, opts={"compare_type": True})
        differenze = compare_metadata(contesto, Base.metadata)
    assert differenze == []


def test_downgrade_base_svuota_lo_schema(alembic_cfg):
    cfg, url = alembic_cfg
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    assert set(inspect(create_engine(url)).get_table_names()) <= {"alembic_version"}
