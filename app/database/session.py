import os
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker
from app.config import settings

# Asegurar que el directorio data exista para SQLite
db_path = settings.DATABASE_URL.replace("sqlite:///", "")
if db_path.startswith("./"):
    db_path = db_path[2:]
db_file = Path(db_path)
if db_file.parent and not db_file.parent.exists():
    os.makedirs(db_file.parent, exist_ok=True)

# Crear Engine con configuraciones optimizadas para SQLite concurrente
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30},
    echo=(settings.LOG_LEVEL == "DEBUG")
)

# Habilitar modo WAL (Write-Ahead Logging) y Foreign Keys en SQLite para evitar bloqueos
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

def auto_migrate_db():
    """Comprueba y añade columnas faltantes automáticamente en SQLite."""
    try:
        with engine.connect() as conn:
            # Comprobar si existe tabla scripts
            res = conn.exec_driver_sql("PRAGMA table_info(scripts)").fetchall()
            if res:
                cols = [r[1] for r in res]
                if "category" not in cols:
                    conn.exec_driver_sql("ALTER TABLE scripts ADD COLUMN category VARCHAR(100) DEFAULT 'Sin categorizar' NOT NULL")
                    conn.commit()
    except Exception:
        pass

def get_db():
    """Generador de sesión SQLAlchemy para FastAPI y Workers"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
