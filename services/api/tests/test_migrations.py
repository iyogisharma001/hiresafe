from alembic import command
from sqlalchemy import create_engine, inspect

from tests.conftest import alembic_config


def test_upgrade_creates_app_and_job_tables(database_url: str) -> None:
    engine = create_engine(database_url)
    tables = set(inspect(engine).get_table_names())
    engine.dispose()
    assert "checks" in tables
    assert "procrastinate_jobs" in tables


def test_hiresafe_branch_downgrades_and_upgrades_again(database_url: str) -> None:
    config = alembic_config(database_url)
    command.downgrade(config, "hiresafe@base")
    engine = create_engine(database_url)
    assert "checks" not in inspect(engine).get_table_names()
    command.upgrade(config, "heads")
    assert "checks" in inspect(engine).get_table_names()
    engine.dispose()
