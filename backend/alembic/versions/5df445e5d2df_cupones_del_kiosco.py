"""cupones del kiosco (TPI 1 2026)

Revision ID: 5df445e5d2df
Revises: eef8988c63be
Create Date: 2026-12-01 18:38:02.383982

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '5df445e5d2df'
down_revision: Union[str, Sequence[str], None] = 'eef8988c63be'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('coupons',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.String(length=30), nullable=False),
    sa.Column('description', sa.String(length=120), nullable=False),
    sa.Column('kind', sa.String(length=10), nullable=False),
    sa.Column('value', sa.Numeric(precision=12, scale=2), nullable=False),
    sa.Column('valid_from', sa.Date(), nullable=False),
    sa.Column('valid_until', sa.Date(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=True),
    sa.Column('max_uses', sa.Integer(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('code')
    )
    op.add_column('stock_movements', sa.Column('coupon_id', sa.Integer(), nullable=True))
    op.add_column('stock_movements', sa.Column('discount', sa.Numeric(precision=12, scale=2), nullable=True))
    op.create_index(op.f('ix_stock_movements_coupon_id'), 'stock_movements', ['coupon_id'], unique=False)
    op.create_foreign_key('fk_stock_movements_coupon_id', 'stock_movements', 'coupons', ['coupon_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    # WARNING: constraint name is None; this directive will fail as
    # rendered.  Add a name, or use a naming convention; see
    # https://alembic.sqlalchemy.org/en/latest/naming.html
    op.drop_constraint('fk_stock_movements_coupon_id', 'stock_movements', type_='foreignkey')
    op.drop_index(op.f('ix_stock_movements_coupon_id'), table_name='stock_movements')
    op.drop_column('stock_movements', 'discount')
    op.drop_column('stock_movements', 'coupon_id')
    op.drop_table('coupons')
