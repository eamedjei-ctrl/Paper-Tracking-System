"""Alembic setup. You rarely edit this file.

alembic revision --autogenerate -m "add documents"   # compare models to the database, write a migration
alembic upgrade head                                  # apply all migrations
"""

from logging.config import fileConfig

from sqlalchemy import engine_from_config, pool

from alembic import context
from app.core.config import get_settings
from app.models import Base  # importing app.models registers every table

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url.replace("%", "%%"))
if config.config_file_name:
    fileConfig(config.config_file_name)
target_metadata = Base.metadata

# Indexes Alembic can't compare reliably (expression indexes: the database reports the
# expression in a slightly different text form, so Alembic would think it changed every time).
# They are created by hand in their migration; autogenerate/check simply skip them.
SKIP_COMPARE = {"ix_documents_search_fts"}


def include_object(obj, name, type_, reflected, compare_to) -> bool:
    return not (type_ == "index" and name in SKIP_COMPARE)


def run_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    engine = engine_from_config(
        config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    with engine.connect() as conn:
        # render_as_batch lets migrations alter columns on SQLite too
        context.configure(
            connection=conn,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()


run_offline() if context.is_offline_mode() else run_online()
