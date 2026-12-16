"""Add the meesho_product staging table for clipped Meesho products

Revision ID: e2f3a4b5c6d7
Revises: d1e4f5a6b7c8
Create Date: 2026-12-16 19:10:00.000000
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'e2f3a4b5c6d7'
down_revision = 'd1e4f5a6b7c8'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        'meesho_product',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('meesho_sku', sa.String(length=80), nullable=False),
        sa.Column('title', sa.String(length=300), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('brand', sa.String(length=120), nullable=True),
        sa.Column('category', sa.String(length=120), nullable=True),
        sa.Column('mrp', sa.Float(), nullable=True),
        sa.Column('meesho_price', sa.Float(), nullable=True),
        sa.Column('rating', sa.Float(), nullable=True),
        sa.Column('review_count', sa.Integer(), nullable=True),
        sa.Column('stock', sa.Integer(), nullable=True),
        sa.Column('images_json', sa.Text(), nullable=True),
        sa.Column('metadata_json', sa.Text(), nullable=True),
        sa.Column('source_url', sa.String(length=500), nullable=True),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('product.id'), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
    )
    op.create_index(
        'ix_meesho_product_meesho_sku', 'meesho_product', ['meesho_sku'], unique=True
    )


def downgrade():
    op.drop_index('ix_meesho_product_meesho_sku', table_name='meesho_product')
    op.drop_table('meesho_product')
