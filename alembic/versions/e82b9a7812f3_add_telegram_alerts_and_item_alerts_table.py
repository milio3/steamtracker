"""add telegram alerts and item alerts table

Revision ID: e82b9a7812f3
Revises: d71a82f34e12
Create Date: 2026-08-24 10:55:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e82b9a7812f3'
down_revision: Union[str, Sequence[str], None] = 'd71a82f34e12'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    
    # Añadir columnas a tracked_items si no existen
    cols_ti = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(tracked_items)").fetchall()]
    if "telegram_notifications_enabled" not in cols_ti:
        op.add_column('tracked_items', sa.Column('telegram_notifications_enabled', sa.Boolean(), nullable=False, server_default='0'))
    if "alert_cooldown" not in cols_ti:
        op.add_column('tracked_items', sa.Column('alert_cooldown', sa.String(length=50), nullable=False, server_default='1d'))
    if "last_alert_sent_at" not in cols_ti:
        op.add_column('tracked_items', sa.Column('last_alert_sent_at', sa.DateTime(), nullable=True))

    # Crear tabla item_alerts si no existe
    tables = [r[0] for r in conn.exec_driver_sql("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
    if "item_alerts" not in tables:
        op.create_table(
            'item_alerts',
            sa.Column('alert_id', sa.Integer(), nullable=False),
            sa.Column('item_id', sa.Integer(), nullable=False),
            sa.Column('check_id', sa.Integer(), nullable=True),
            sa.Column('trigger_price', sa.Float(), nullable=False),
            sa.Column('target_price', sa.Float(), nullable=True),
            sa.Column('condition', sa.String(length=10), nullable=False, server_default='lte'),
            sa.Column('status', sa.String(length=20), nullable=False, server_default='PENDING'),
            sa.Column('response_id', sa.Integer(), nullable=True),
            sa.Column('error_message', sa.Text(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
            sa.Column('sent_at', sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(['check_id'], ['price_checks.check_id'], ondelete='SET NULL'),
            sa.ForeignKeyConstraint(['item_id'], ['tracked_items.item_id'], ondelete='CASCADE'),
            sa.PrimaryKeyConstraint('alert_id')
        )
        op.create_index(op.f('ix_item_alerts_alert_id'), 'item_alerts', ['alert_id'], unique=False)
        op.create_index(op.f('ix_item_alerts_item_id'), 'item_alerts', ['item_id'], unique=False)
        op.create_index(op.f('ix_item_alerts_status'), 'item_alerts', ['status'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_item_alerts_status'), table_name='item_alerts')
    op.drop_index(op.f('ix_item_alerts_item_id'), table_name='item_alerts')
    op.drop_index(op.f('ix_item_alerts_alert_id'), table_name='item_alerts')
    op.drop_table('item_alerts')
    
    with op.batch_alter_table('tracked_items', schema=None) as batch_op:
        batch_op.drop_column('last_alert_sent_at')
        batch_op.drop_column('alert_cooldown')
        batch_op.drop_column('telegram_notifications_enabled')
