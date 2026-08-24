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
    """Migra de forma transparente y segura el esquema de SQLite al nuevo modelo normalizado."""
    try:
        # Importar modelos para asegurar que Base.metadata conozca todas las tablas
        import app.models  # noqa: F401
        
        with engine.connect() as conn:
            tables = [r[0] for r in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]

            # Si no hay tablas, crear todo el esquema base directamente
            if not tables:
                Base.metadata.create_all(bind=engine)
                return

            # 1. Migración de categories si tiene el esquema anterior (columna 'name' en vez de 'cat_name')
            if "categories" in tables:
                cols_cat = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(categories)").fetchall()]
                if "name" in cols_cat and "cat_name" not in cols_cat:
                    conn.exec_driver_sql("""
                        CREATE TABLE IF NOT EXISTS categories_new (
                            cat_id INTEGER PRIMARY KEY AUTOINCREMENT,
                            cat_name VARCHAR(100) NOT NULL UNIQUE,
                            steam_app_id INTEGER UNIQUE,
                            color VARCHAR(50) NOT NULL DEFAULT 'sky',
                            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                        )
                    """)
                    appid_col = "appid" if "appid" in cols_cat else "NULL"
                    conn.exec_driver_sql(f"""
                        INSERT INTO categories_new (cat_id, cat_name, steam_app_id, color, created_at)
                        SELECT id, name, {appid_col}, color, created_at FROM categories
                    """)
                    conn.exec_driver_sql("DROP TABLE categories")
                    conn.exec_driver_sql("ALTER TABLE categories_new RENAME TO categories")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_categories_cat_id ON categories(cat_id)")
                    conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ix_categories_cat_name ON categories(cat_name)")
                    conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ix_categories_steam_app_id ON categories(steam_app_id) WHERE steam_app_id IS NOT NULL")
                    conn.commit()

            # 2. Migración de tracked_items si tiene el esquema anterior (columna 'config' o 'name')
            if "tracked_items" in tables:
                cols_items = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(tracked_items)").fetchall()]
                if "config" in cols_items or "name" in cols_items or "item_id" not in cols_items:
                    conn.exec_driver_sql("""
                        CREATE TABLE IF NOT EXISTS tracked_items_new (
                            item_id INTEGER PRIMARY KEY AUTOINCREMENT,
                            market_hash_name VARCHAR(255) NOT NULL,
                            steam_app_id INTEGER,
                            steam_url TEXT NOT NULL,
                            item_icon_url TEXT,
                            target_price REAL,
                            target_price_condition VARCHAR(10) NOT NULL DEFAULT 'lte',
                            currency VARCHAR(10) NOT NULL DEFAULT 'EUR',
                            description VARCHAR(255),
                            state VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
                            cron_expression VARCHAR(100) NOT NULL DEFAULT '*/30 * * * *',
                            telegram_notifications_enabled BOOLEAN NOT NULL DEFAULT 0,
                            alert_cooldown VARCHAR(50) NOT NULL DEFAULT '1d',
                            last_alert_sent_at DATETIME,
                            created_at DATETIME NOT NULL,
                            updated_at DATETIME NOT NULL,
                            next_run_at DATETIME,
                            FOREIGN KEY(steam_app_id) REFERENCES categories(steam_app_id)
                        )
                    """)
                    has_mhn = "market_hash_name" in cols_items
                    mhn_sql = "COALESCE(market_hash_name, json_extract(config, '$.market_hash_name'), name)" if has_mhn else "COALESCE(json_extract(config, '$.market_hash_name'), name)"
                    conn.exec_driver_sql(f"""
                        INSERT INTO tracked_items_new (
                            item_id,
                            market_hash_name,
                            steam_app_id,
                            steam_url,
                            item_icon_url,
                            target_price,
                            target_price_condition,
                            currency,
                            description,
                            state,
                            cron_expression,
                            created_at,
                            updated_at,
                            next_run_at
                        )
                        SELECT
                            id,
                            {mhn_sql},
                            COALESCE(json_extract(config, '$.appid'), (SELECT steam_app_id FROM categories WHERE cat_name = tracked_items.category LIMIT 1), 730),
                            COALESCE(json_extract(config, '$.steam_url'), ''),
                            json_extract(config, '$.item_icon_url'),
                            CAST(json_extract(config, '$.target_price') AS REAL),
                            COALESCE(json_extract(config, '$.target_price_condition'), 'lte'),
                            COALESCE(json_extract(config, '$.currency'), 'EUR'),
                            description,
                            state,
                            cron_expression,
                            created_at,
                            updated_at,
                            next_run_at
                        FROM tracked_items
                    """)
                    conn.exec_driver_sql("DROP TABLE tracked_items")
                    conn.exec_driver_sql("ALTER TABLE tracked_items_new RENAME TO tracked_items")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_tracked_items_item_id ON tracked_items(item_id)")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_tracked_items_market_hash_name ON tracked_items(market_hash_name)")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_tracked_items_steam_app_id ON tracked_items(steam_app_id)")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_tracked_items_state ON tracked_items(state)")
                    conn.commit()

            # 3. Migración de price_checks (asegurar columnas y orden)
            if "price_checks" in tables:
                cols_checks = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(price_checks)").fetchall()]
                # Verificar si started_at no es la penúltima columna
                if len(cols_checks) >= 9 and cols_checks[-2] != "started_at":
                    conn.exec_driver_sql("""
                        CREATE TABLE IF NOT EXISTS price_checks_new (
                            check_id INTEGER PRIMARY KEY AUTOINCREMENT,
                            item_id INTEGER NOT NULL,
                            trigger_type VARCHAR(20) NOT NULL DEFAULT 'MANUAL',
                            status VARCHAR(20) NOT NULL DEFAULT 'RUNNING',
                            result JSON,
                            error_message TEXT,
                            log_output TEXT,
                            started_at DATETIME NOT NULL,
                            finished_at DATETIME,
                            FOREIGN KEY(item_id) REFERENCES tracked_items(item_id) ON DELETE CASCADE
                        )
                    """)
                    id_col = "check_id" if "check_id" in cols_checks else "id"
                    conn.exec_driver_sql(f"""
                        INSERT INTO price_checks_new (
                            check_id,
                            item_id,
                            trigger_type,
                            status,
                            result,
                            error_message,
                            log_output,
                            started_at,
                            finished_at
                        )
                        SELECT
                            {id_col},
                            item_id,
                            trigger_type,
                            status,
                            result,
                            error_message,
                            log_output,
                            started_at,
                            finished_at
                        FROM price_checks
                    """)
                    conn.exec_driver_sql("DROP TABLE price_checks")
                    conn.exec_driver_sql("ALTER TABLE price_checks_new RENAME TO price_checks")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_price_checks_check_id ON price_checks(check_id)")
                    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_price_checks_item_id ON price_checks(item_id)")
                    conn.commit()

            # 4. Asegurar columnas de alertas y notificaciones en tracked_items
            if "tracked_items" in tables:
                cols_ti = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(tracked_items)").fetchall()]
                if "telegram_notifications_enabled" not in cols_ti:
                    conn.exec_driver_sql("ALTER TABLE tracked_items ADD COLUMN telegram_notifications_enabled BOOLEAN NOT NULL DEFAULT 0")
                if "alert_cooldown" not in cols_ti:
                    conn.exec_driver_sql("ALTER TABLE tracked_items ADD COLUMN alert_cooldown VARCHAR(50) NOT NULL DEFAULT '1d'")
                if "last_alert_sent_at" not in cols_ti:
                    conn.exec_driver_sql("ALTER TABLE tracked_items ADD COLUMN last_alert_sent_at DATETIME")
                conn.commit()

            # 5. Crear tabla item_alerts si no existe
            if "item_alerts" not in tables:
                conn.exec_driver_sql("""
                    CREATE TABLE IF NOT EXISTS item_alerts (
                        alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        item_id INTEGER NOT NULL,
                        check_id INTEGER,
                        trigger_price REAL NOT NULL,
                        target_price REAL,
                        condition VARCHAR(10) NOT NULL DEFAULT 'lte',
                        status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                        response_id INTEGER,
                        error_message TEXT,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        sent_at DATETIME,
                        FOREIGN KEY(item_id) REFERENCES tracked_items(item_id) ON DELETE CASCADE,
                        FOREIGN KEY(check_id) REFERENCES price_checks(check_id) ON DELETE SET NULL
                    )
                """)
                conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_item_alerts_alert_id ON item_alerts(alert_id)")
                conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_item_alerts_item_id ON item_alerts(item_id)")
                conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_item_alerts_status ON item_alerts(status)")
                conn.commit()

    except Exception as exc:
        print(f"Error en auto_migrate_db: {exc}")

def get_db():
    """Generador de sesión SQLAlchemy para FastAPI y Workers"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Ejecutar migración automática al cargar el módulo
try:
    auto_migrate_db()
except Exception as _e:
    print(f"Error en auto_migrate_db al importar session: {_e}")
