"""Ambiente Alembic di Buby Rent.

L'URL del database arriva da ``DATABASE_URL`` tramite ``app.config.settings``,
cosi' migrazioni e applicazione usano sempre la stessa configurazione.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool
from sqlalchemy.types import TypeDecorator

from app import models  # noqa: F401  (registra tutti i modelli su Base.metadata)
from app.config import settings
from app.database import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Le password nell'URL contengono spesso '%': vanno raddoppiate per ConfigParser.
# DATABASE_URL_DIRECT (primario) ha la precedenza: le migrazioni non devono
# passare da PgBouncer (DDL in transaction pooling è fonte di problemi).
_url_migrazioni = settings.database_url_direct or settings.database_url
config.set_main_option("sqlalchemy.url", _url_migrazioni.replace("%", "%%"))
target_metadata = Base.metadata


def render_item(type_, obj, autogen_context):
    """Le migrazioni non devono dipendere dal codice applicativo.

    I tipi custom (es. ``StringaCifrata``) vengono scritti come il tipo SQL
    sottostante: nel database una colonna cifrata e' semplicemente ``TEXT``.
    """
    if type_ == "type" and isinstance(obj, TypeDecorator):
        impl = obj.impl() if isinstance(obj.impl, type) else obj.impl
        return f"sa.{impl.__class__.__name__}()"
    return False


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        render_item=render_item,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            render_item=render_item,
            # SQLite (usato nei test) non supporta ALTER: serve il batch mode.
            render_as_batch=connection.dialect.name == "sqlite",
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
