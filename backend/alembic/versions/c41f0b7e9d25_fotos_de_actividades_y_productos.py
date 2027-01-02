"""fotos de las actividades y de los productos (prototipo 2026)

Revision ID: c41f0b7e9d25
Revises: 7d2c5e90a1b4
"""
import sqlalchemy as sa
from alembic import op

revision = 'c41f0b7e9d25'
down_revision = '7d2c5e90a1b4'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('pictures', sa.Column('id', sa.Integer(), primary_key=True),
                    sa.Column('content_type', sa.String(length=30), nullable=False),
                    sa.Column('content', sa.LargeBinary(), nullable=False))
    for table in ('activities', 'products'):
        op.add_column(table, sa.Column('picture_id', sa.Integer(), nullable=True))
        op.create_foreign_key(f'{table}_picture_id_fkey', table, 'pictures', ['picture_id'], ['id'])


def downgrade() -> None:
    for table in ('activities', 'products'):
        op.drop_constraint(f'{table}_picture_id_fkey', table, type_='foreignkey')
        op.drop_column(table, 'picture_id')
    op.drop_table('pictures')
