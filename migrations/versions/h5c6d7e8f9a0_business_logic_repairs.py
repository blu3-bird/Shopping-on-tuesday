"""business logic repair columns, outbox and cart uniqueness

Revision ID: h5c6d7e8f9a0
Revises: g4b5c6d7e8f9
"""
from alembic import op
import sqlalchemy as sa

revision = 'h5c6d7e8f9a0'
down_revision = 'g4b5c6d7e8f9'
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table('product') as batch:
        batch.add_column(sa.Column('archived_at', sa.DateTime(), nullable=True))

    with op.batch_alter_table('order') as batch:
        batch.add_column(sa.Column('payment_method', sa.String(length=20), nullable=False, server_default='cod'))
        batch.add_column(sa.Column('stock_released_at', sa.DateTime(), nullable=True))
        batch.add_column(sa.Column('expired_at', sa.DateTime(), nullable=True))
        batch.add_column(sa.Column('checkout_key', sa.String(length=64), nullable=True))
        batch.add_column(sa.Column('dispatch_date', sa.Date(), nullable=True))
        batch.create_unique_constraint('uq_order_checkout_key', ['checkout_key'])

    with op.batch_alter_table('order_item') as batch:
        batch.add_column(sa.Column('product_name', sa.String(length=200), nullable=True))
    # Keep the best available name for old order lines.
    op.execute(
        "UPDATE order_item SET product_name = product.name "
        "FROM product WHERE product.id = order_item.product_id AND order_item.product_name IS NULL"
    )

    op.create_table(
        'email_outbox',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('to_address', sa.String(length=200), nullable=False),
        sa.Column('subject', sa.String(length=300), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('event_key', sa.String(length=120), nullable=True, unique=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='pending'),
        sa.Column('attempts', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_error', sa.String(length=300), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.Column('sent_at', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_email_outbox_status', 'email_outbox', ['status'])

    # Merge duplicate cart lines before the unique rule goes on.
    op.execute(
        "UPDATE cart_item SET quantity = totals.total FROM ("
        "SELECT cart_id, product_id, MIN(id) AS keep_id, SUM(quantity) AS total "
        "FROM cart_item GROUP BY cart_id, product_id) AS totals "
        "WHERE cart_item.id = totals.keep_id AND cart_item.quantity <> totals.total"
    )
    op.execute(
        "DELETE FROM cart_item a USING cart_item b "
        "WHERE a.cart_id = b.cart_id AND a.product_id = b.product_id AND a.id > b.id"
    )
    with op.batch_alter_table('cart_item') as batch:
        batch.create_unique_constraint('uq_cart_item_cart_product', ['cart_id', 'product_id'])


def downgrade():
    with op.batch_alter_table('cart_item') as batch:
        batch.drop_constraint('uq_cart_item_cart_product', type_='unique')
    op.execute('DROP INDEX IF EXISTS ix_email_outbox_status')
    op.drop_table('email_outbox')
    with op.batch_alter_table('order_item') as batch:
        batch.drop_column('product_name')
    with op.batch_alter_table('order') as batch:
        batch.drop_constraint('uq_order_checkout_key', type_='unique')
        batch.drop_column('dispatch_date')
        batch.drop_column('checkout_key')
        batch.drop_column('expired_at')
        batch.drop_column('stock_released_at')
        batch.drop_column('payment_method')
    with op.batch_alter_table('product') as batch:
        batch.drop_column('archived_at')
