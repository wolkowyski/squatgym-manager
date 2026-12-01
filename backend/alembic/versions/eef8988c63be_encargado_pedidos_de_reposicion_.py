"""encargado: pedidos de reposición, novedades y confirmación de jornadas (diseño 2026)

Revision ID: eef8988c63be
Revises: a001bb6097c3
Create Date: 2026-12-01 18:31:46.398886

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'eef8988c63be'
down_revision: Union[str, Sequence[str], None] = 'a001bb6097c3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('logbook_entries',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=False),
    sa.Column('at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('description', sa.Text(), nullable=False),
    sa.Column('employee_id', sa.Integer(), nullable=True),
    sa.Column('class_session_id', sa.Integer(), nullable=True),
    sa.Column('created_by_id', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ),
    sa.ForeignKeyConstraint(['class_session_id'], ['class_sessions.id'], ),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_logbook_entries_at'), 'logbook_entries', ['at'], unique=False)
    op.create_index(op.f('ix_logbook_entries_branch_id'), 'logbook_entries', ['branch_id'], unique=False)
    op.create_table('restock_orders',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('branch_id', sa.Integer(), nullable=False),
    sa.Column('supplier', sa.String(length=80), nullable=True),
    sa.Column('notes', sa.String(length=300), nullable=True),
    sa.Column('status', sa.Enum('requested', 'received', 'cancelled', name='restockstatus', native_enum=False, length=30), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('created_by_id', sa.Integer(), nullable=False),
    sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('closed_by_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['branch_id'], ['branches.id'], ),
    sa.ForeignKeyConstraint(['closed_by_id'], ['users.id'], ),
    sa.ForeignKeyConstraint(['created_by_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_restock_orders_branch_id'), 'restock_orders', ['branch_id'], unique=False)
    op.create_table('restock_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('order_id', sa.Integer(), nullable=False),
    sa.Column('product_id', sa.Integer(), nullable=False),
    sa.Column('quantity', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['order_id'], ['restock_orders.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_restock_items_order_id'), 'restock_items', ['order_id'], unique=False)
    op.add_column('work_days', sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('work_days', sa.Column('confirmed_by_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_work_days_confirmed_by_id', 'work_days', 'users', ['confirmed_by_id'], ['id'])


def downgrade() -> None:
    """Downgrade schema."""
    # WARNING: constraint name is None; this directive will fail as
    # rendered.  Add a name, or use a naming convention; see
    # https://alembic.sqlalchemy.org/en/latest/naming.html
    op.drop_constraint('fk_work_days_confirmed_by_id', 'work_days', type_='foreignkey')
    op.drop_column('work_days', 'confirmed_by_id')
    op.drop_column('work_days', 'confirmed_at')
    op.drop_index(op.f('ix_restock_items_order_id'), table_name='restock_items')
    op.drop_table('restock_items')
    op.drop_index(op.f('ix_restock_orders_branch_id'), table_name='restock_orders')
    op.drop_table('restock_orders')
    op.drop_index(op.f('ix_logbook_entries_branch_id'), table_name='logbook_entries')
    op.drop_index(op.f('ix_logbook_entries_at'), table_name='logbook_entries')
    op.drop_table('logbook_entries')
