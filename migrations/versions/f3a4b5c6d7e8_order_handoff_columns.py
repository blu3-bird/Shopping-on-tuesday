"""Add Meesho handoff and tracking columns to order and order_item

Revision ID: f3a4b5c6d7e8
Revises: e2f3a4b5c6d7
Create Date: 2026-12-23 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'f3a4b5c6d7e8'
down_revision = 'e2f3a4b5c6d7'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('order') as batch:
        batch.add_column(sa.Column('meesho_order_number', sa.String(length=80), nullable=True))
        batch.add_column(sa.Column('bought_at', sa.DateTime(), nullable=True))
        batch.add_column(sa.Column('tracking_number', sa.String(length=80), nullable=True))
        batch.add_column(sa.Column('tracking_courier', sa.String(length=80), nullable=True))
        batch.add_column(sa.Column('shipped_at', sa.DateTime(), nullable=True))
    with op.batch_alter_table('order_item') as batch:
        batch.add_column(sa.Column('meesho_sku', sa.String(length=80), nullable=True))
        batch.add_column(sa.Column('meesho_price', sa.Float(), nullable=True))
        batch.add_column(sa.Column('source_url', sa.String(length=500), nullable=True))


def downgrade():
    with op.batch_alter_table('order_item') as batch:
        batch.drop_column('source_url')
        batch.drop_column('meesho_price')
        batch.drop_column('meesho_sku')
    with op.batch_alter_table('order') as batch:
        batch.drop_column('shipped_at')
        batch.drop_column('tracking_courier')
        batch.drop_column('tracking_number')
        batch.drop_column('bought_at')
        batch.drop_column('meesho_order_number')
