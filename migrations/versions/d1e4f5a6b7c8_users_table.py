"""One users table with a role, email verification and TOTP fields

Revision ID: d1e4f5a6b7c8
Revises: c8d2e3f4a5b6
Create Date: 2026-12-14 21:00:00.000000

The old `customer` table is renamed to `users`, so carts and orders keep
their customer_id values and their foreign keys follow the name. Admin rows
move in as `role='admin'` with fresh ids. Old rows count as verified, so
nobody is locked out by this step.

The migration stops on a clash: an admin with the same username or email as
a customer. Rename that row first.
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'd1e4f5a6b7c8'
down_revision = 'c8d2e3f4a5b6'
branch_labels = None
depends_on = None


def upgrade():
    op.rename_table('customer', 'users')

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.add_column(
            sa.Column('role', sa.String(length=20), nullable=False, server_default='customer')
        )
        batch_op.add_column(sa.Column('email_verified_at', sa.DateTime(), nullable=True))
        batch_op.add_column(sa.Column('totp_secret', sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column('totp_enabled_at', sa.DateTime(), nullable=True))

    conn = op.get_bind()
    conn.execute(sa.text(
        'UPDATE users SET email_verified_at = COALESCE(created_at, CURRENT_TIMESTAMP)'
    ))

    admins = conn.execute(sa.text(
        'SELECT id, username, email, password_hash, created_at FROM admin ORDER BY id'
    )).fetchall()
    next_id = (conn.execute(sa.text('SELECT MAX(id) FROM users')).scalar() or 0) + 1

    for offset, admin in enumerate(admins):
        conn.execute(
            sa.text(
                'INSERT INTO users (id, username, email, password_hash, role, created_at, email_verified_at) '
                'VALUES (:id, :username, :email, :password_hash, :role, :created_at, '
                'COALESCE(:created_at, CURRENT_TIMESTAMP))'
            ),
            {
                'id': next_id + offset,
                'username': admin.username,
                'email': admin.email,
                'password_hash': admin.password_hash,
                'role': 'admin',
                'created_at': admin.created_at,
            },
        )

    # Postgres keeps a sequence behind the id column; move it past the new rows.
    if conn.dialect.name == 'postgresql':
        conn.execute(sa.text(
            "SELECT setval(pg_get_serial_sequence('users', 'id'), (SELECT MAX(id) FROM users))"
        ))

    op.drop_table('admin')


def downgrade():
    op.create_table(
        'admin',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('username', sa.String(), nullable=False),
        sa.Column('email', sa.String(length=80), nullable=False),
        sa.Column('password_hash', sa.String(length=200), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('username'),
        sa.UniqueConstraint('email'),
    )

    conn = op.get_bind()
    conn.execute(sa.text(
        'INSERT INTO admin (username, email, password_hash, created_at) '
        "SELECT username, email, password_hash, created_at FROM users WHERE role = 'admin'"
    ))
    conn.execute(sa.text("DELETE FROM users WHERE role = 'admin'"))

    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_column('totp_enabled_at')
        batch_op.drop_column('totp_secret')
        batch_op.drop_column('email_verified_at')
        batch_op.drop_column('role')

    op.rename_table('users', 'customer')
