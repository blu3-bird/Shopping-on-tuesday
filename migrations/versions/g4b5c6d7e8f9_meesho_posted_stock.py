"""add posted_stock to meesho_product

Revision ID: g4b5c6d7e8f9
Revises: f3a4b5c6d7e8
"""
from alembic import op
import sqlalchemy as sa

revision = 'g4b5c6d7e8f9'
down_revision = 'f3a4b5c6d7e8'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('meesho_product', schema=None) as batch_op:
        batch_op.add_column(sa.Column('posted_stock', sa.Integer(), nullable=True))
    # Old rows were all posted with stock 1.
    op.execute('UPDATE meesho_product SET posted_stock = stock WHERE product_id IS NOT NULL')


def downgrade():
    with op.batch_alter_table('meesho_product', schema=None) as batch_op:
        batch_op.drop_column('posted_stock')
