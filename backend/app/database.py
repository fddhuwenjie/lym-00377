from sqlalchemy import create_engine, event, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from .config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False
)


@event.listens_for(engine, "connect")
def enable_sqlite_extensions(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA compile_options")
        has_fts5 = any('FTS5' in row[0] for row in cursor.fetchall())
        if not has_fts5:
            try:
                cursor.execute("SELECT load_extension('fts5')")
            except Exception:
                pass
    except Exception:
        pass
    cursor.close()


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_fts5(db):
    db.execute(text("""
        CREATE VIRTUAL TABLE IF NOT EXISTS article_fts 
        USING fts5(
            title, 
            content, 
            tags,
            content='article',
            content_rowid='id',
            tokenize='unicode61'
        )
    """))
    db.commit()


def rebuild_fts_index(db):
    db.execute(text("INSERT INTO article_fts(article_fts) VALUES('rebuild')"))
    db.commit()
