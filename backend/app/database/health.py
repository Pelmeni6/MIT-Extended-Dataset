from sqlalchemy import create_engine, text

DEFAULT_CONNECT_TIMEOUT_SECONDS = 2


def check_database_connection(
    database_url: str,
    connect_timeout: int = DEFAULT_CONNECT_TIMEOUT_SECONDS,
) -> None:
    if not database_url.strip():
        raise RuntimeError("Database connection is not configured")

    engine = create_engine(
        database_url,
        connect_args={"connect_timeout": connect_timeout},
    )
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    finally:
        engine.dispose()
