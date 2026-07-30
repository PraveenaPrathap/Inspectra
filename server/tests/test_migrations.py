import io
import pathlib
import sys

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.orm import configure_mappers


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from app.database import engine
from app.models import Base


def alembic_config(output_buffer=None):
    config = Config(str(SERVER_ROOT / "alembic.ini"), output_buffer=output_buffer)
    config.set_main_option("script_location", str(SERVER_ROOT / "migrations"))
    return config


def test_models_configure_and_include_foundation_tables():
    configure_mappers()

    assert {
        "users",
        "user_sessions",
        "verification_tokens",
        "repositories",
        "repository_snapshots",
        "jobs",
        "audit_events",
    }.issubset(Base.metadata.tables)


def test_database_is_at_the_single_migration_head():
    config = alembic_config()
    scripts = ScriptDirectory.from_config(config)

    with engine.connect() as connection:
        current_heads = MigrationContext.configure(connection).get_current_heads()

    assert current_heads == (scripts.get_current_head(),)


def test_downgrade_sql_can_be_generated_without_changing_database():
    output = io.StringIO()
    config = alembic_config(output)

    command.downgrade(config, "20260730_03:base", sql=True)

    sql = output.getvalue()
    assert "DROP TABLE audit_events" in sql
    assert "DROP COLUMN public_id" in sql
