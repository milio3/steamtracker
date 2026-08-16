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
            # Comprobar si existe tabla scripts y columna category
            res = conn.exec_driver_sql("PRAGMA table_info(scripts)").fetchall()
            if res:
                cols = [r[1] for r in res]
                if "category" not in cols:
                    conn.exec_driver_sql("ALTER TABLE scripts ADD COLUMN category VARCHAR(100) DEFAULT 'Sin categorizar' NOT NULL")
                    conn.commit()

            # Comprobar si existe tabla categories y columna color
            res_cat = conn.exec_driver_sql("PRAGMA table_info(categories)").fetchall()
            if res_cat:
                cols_cat = [r[1] for r in res_cat]
                if "color" not in cols_cat:
                    conn.exec_driver_sql("ALTER TABLE categories ADD COLUMN color VARCHAR(50) DEFAULT 'sky' NOT NULL")
                    conn.commit()

            # Comprobar si existe tabla executions y columna trigger_type
            res_exec = conn.exec_driver_sql("PRAGMA table_info(executions)").fetchall()
            if res_exec:
                cols_exec = [r[1] for r in res_exec]
                if "trigger_type" not in cols_exec:
                    conn.exec_driver_sql("ALTER TABLE executions ADD COLUMN trigger_type VARCHAR(20) DEFAULT 'MANUAL' NOT NULL")
                    conn.commit()

            # Normalizar plugin_type a steam_market
            if res:
                conn.exec_driver_sql("UPDATE scripts SET plugin_type='steam_market' WHERE plugin_type='skinsmonkey'")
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
