"""medio de pago de las ventas del kiosco (historial de ventas del prototipo 2026)

Revision ID: 7d2c5e90a1b4
Revises: 4ad9cebf68dc
"""
import sqlalchemy as sa
from alembic import op

revision = '7d2c5e90a1b4'
down_revision = '4ad9cebf68dc'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('stock_movements', sa.Column('method', sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column('stock_movements', 'method')
