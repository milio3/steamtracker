"""Restructure schema and extract config to columns

Revision ID: d71a82f34e12
Revises: cbddab426d49
Create Date: 2026-08-24 01:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd71a82f34e12'
down_revision: Union[str, Sequence[str], None] = 'cbddab426d49'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # 1. Migración de la tabla categories
    conn.exec_driver_sql("""
        CREATE TABLE IF NOT EXISTS categories_new (
            cat_id INTEGER PRIMARY KEY AUTOINCREMENT,
            cat_name VARCHAR(100) NOT NULL UNIQUE,
            steam_app_id INTEGER UNIQUE,
            color VARCHAR(50) NOT NULL DEFAULT 'sky',
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.exec_driver_sql("""
        INSERT INTO categories_new (cat_id, cat_name, steam_app_id, color, created_at)
        SELECT id, name, appid, color, created_at FROM categories
    """)
    conn.exec_driver_sql("DROP TABLE categories")
    conn.exec_driver_sql("ALTER TABLE categories_new RENAME TO categories")
    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_categories_cat_id ON categories(cat_id)")
    conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ix_categories_cat_name ON categories(cat_name)")
    conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ix_categories_steam_app_id ON categories(steam_app_id) WHERE steam_app_id IS NOT NULL")

    # 2. Migración de la tabla tracked_items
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
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL,
            next_run_at DATETIME,
            FOREIGN KEY(steam_app_id) REFERENCES categories(steam_app_id)
        )
    """)
    conn.exec_driver_sql("""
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
            COALESCE(market_hash_name, json_extract(config, '$.market_hash_name'), name),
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

    # 3. Migración de la tabla price_checks (reordenar started_at y finished_at al final)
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
    conn.exec_driver_sql("""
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
            check_id,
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
    conn.exec_driver_sql("CREATE INDEX IF NOT EXISTS ix_price_checks_status ON price_checks(status)")


def downgrade() -> None:
    pass
