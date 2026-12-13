"""Add slug and status to Product

Revision ID: c8d2e3f4a5b6
Revises: b7c1d2e3f4a5
Create Date: 2026-12-13 11:05:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c8d2e3f4a5b6'
down_revision = 'b7c1d2e3f4a5'
branch_labels = None
depends_on = None


def upgrade():
    # Existing rows go live, so the shop does not look empty after this step.
    with op.batch_alter_table('product', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('slug', sa.String(length=120), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                'status',
                sa.String(length=20),
                nullable=False,
                server_default='published',
            )
        )
        batch_op.create_index(batch_op.f('ix_product_slug'), ['slug'], unique=True)
        batch_op.create_index(batch_op.f('ix_product_status'), ['status'], unique=False)


def downgrade():
    with op.batch_alter_table('product', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_product_status'))
        batch_op.drop_index(batch_op.f('ix_product_slug'))
        batch_op.drop_column('status')
        batch_op.drop_column('slug')
