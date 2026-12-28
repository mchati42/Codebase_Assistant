from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


BACKEND_DIR = Path(__file__).resolve().parents[2]
APP_TABLES = {
    "users",
    "auth_tokens",
    "repositories",
    "code_chunks",
    "conversations",
    "messages",
}


def normalize_database_url(database_url: str) -> str:
    """Use the installed psycopg driver for plain PostgreSQL URLs."""
    if database_url.startswith("postgres://"):
        return "postgresql+psycopg://" + database_url[len("postgres://"):]
    if database_url.startswith("postgresql://"):
        return "postgresql+psycopg://" + database_url[len("postgresql://"):]
    return database_url


def create_session_factory(
    database_url: str,
) -> tuple[Engine, sessionmaker[Session]]:
    database_url = normalize_database_url(database_url)
    connect_args = (
        {"check_same_thread": False}
        if database_url.startswith("sqlite")
        else {}
    )
    engine = create_engine(
        database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=1800,
    )
    session_factory = sessionmaker(
        bind=engine,
        class_=Session,
        expire_on_commit=False,
    )
    return engine, session_factory


def _alembic_config(engine: Engine) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.attributes["connection"] = None
    return config


def _run_upgrade(engine: Engine) -> None:
    config = _alembic_config(engine)
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def _stamp_head(engine: Engine) -> None:
    config = _alembic_config(engine)
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.stamp(config, "head")


def _upgrade_legacy_schema(engine: Engine) -> None:
    """Bring a pre-Alembic SQLite database up to the initial revision."""
    from app.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    upgrades = {
        "repositories": "user_id",
        "conversations": "user_id",
    }
    for table, column in upgrades.items():
        if table not in tables:
            continue
        columns = {item["name"] for item in inspector.get_columns(table)}
        if column in columns:
            continue
        with engine.begin() as connection:
            connection.execute(
                text(
                    f"ALTER TABLE {table} ADD COLUMN {column} INTEGER "
                    "REFERENCES users(id)"
                )
            )

    # create_all does not add indexes to existing tables.
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            index.create(bind=engine, checkfirst=True)


def init_db(engine: Engine) -> None:
    """Run Alembic migrations, or adopt an existing pre-Alembic database."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    has_app_tables = bool(tables & APP_TABLES)

    if not has_app_tables:
        _run_upgrade(engine)
        return

    version = None
    if "alembic_version" in tables:
        with engine.connect() as connection:
            version = connection.execute(
                text("SELECT version_num FROM alembic_version LIMIT 1")
            ).scalar()

    if version:
        _run_upgrade(engine)
        return

    # Existing database created before Alembic was added. Upgrade it in place
    # and record the baseline revision so future migrations can run normally.
    _upgrade_legacy_schema(engine)
    _stamp_head(engine)
