"""Add the stock_move table

Revision ID: b7c1d2e3f4a5
Revises: df3204e44ec5
Create Date: 2026-12-13 10:20:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'b7c1d2e3f4a5'
down_revision = 'df3204e44ec5'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'stock_move',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('product_id', sa.Integer(), nullable=False),
        sa.Column('delta', sa.Integer(), nullable=False),
        sa.Column('reason', sa.String(length=20), nullable=False),
        sa.Column('ref', sa.String(length=60), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['product_id'], ['product.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('ref', 'product_id', name='uq_stock_move_ref_product'),
    )


def downgrade():
    op.drop_table('stock_move')
