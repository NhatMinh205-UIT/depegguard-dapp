from __future__ import annotations

from logging.config import fileConfig

from alembic import context

from depegguard.config import get_settings
from depegguard.store import models  # noqa: F401  (nạp model để metadata đủ bảng)
from depegguard.store.db import Base, make_engine

config = context.config
if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _url() -> str:
    # Test truyền URL qua config.set_main_option; chạy tay thì lấy từ DG_DATABASE_URL / mặc định
    return config.get_main_option("sqlalchemy.url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(_url())
    with engine.connect() as connection:
        # render_as_batch: SQLite không ALTER được nhiều thứ, Alembic dựng lại bảng thay vào đó
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
