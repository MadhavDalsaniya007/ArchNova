from sqlalchemy import create_engine, text
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings


def ensure_database_exists() -> None:
    url = make_url(settings.database_url)
    if url.drivername.startswith("mysql") and url.database:
        db_name = url.database
        server_url = url.set(database=None)
        tmp_engine = create_engine(server_url, isolation_level="AUTOCOMMIT", pool_pre_ping=True)
        try:
            with tmp_engine.connect() as conn:
                conn.execute(
                    text(
                        f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                    )
                )
        finally:
            tmp_engine.dispose()


engine = create_engine(settings.database_url, pool_pre_ping=True, pool_recycle=3600)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
