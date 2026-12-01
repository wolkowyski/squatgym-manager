"""planificación de clases (prototipo 2026)

Revision ID: 4ad9cebf68dc
Revises: 5df445e5d2df
Create Date: 2026-12-01 18:42:00.832552

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4ad9cebf68dc'
down_revision: Union[str, Sequence[str], None] = '5df445e5d2df'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('exercises',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=80), nullable=False),
    sa.Column('duration_min', sa.Integer(), nullable=False),
    sa.Column('sets', sa.Integer(), nullable=False),
    sa.Column('intensity', sa.String(length=10), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_table('class_plans',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.Column('teacher_id', sa.Integer(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['teacher_id'], ['employees.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_class_plans_teacher_id'), 'class_plans', ['teacher_id'], unique=False)
    op.create_table('class_plan_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('plan_id', sa.Integer(), nullable=False),
    sa.Column('position', sa.Integer(), nullable=False),
    sa.Column('exercise_id', sa.Integer(), nullable=False),
    sa.Column('duration_min', sa.Integer(), nullable=False),
    sa.Column('sets', sa.Integer(), nullable=False),
    sa.Column('intensity', sa.String(length=10), nullable=False),
    sa.ForeignKeyConstraint(['exercise_id'], ['exercises.id'], ),
    sa.ForeignKeyConstraint(['plan_id'], ['class_plans.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('plan_id', 'position')
    )
    op.create_index(op.f('ix_class_plan_items_plan_id'), 'class_plan_items', ['plan_id'], unique=False)
    op.add_column('class_sessions', sa.Column('plan_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_class_sessions_plan_id', 'class_sessions', 'class_plans', ['plan_id'], ['id'], ondelete='SET NULL')


def downgrade() -> None:
    """Downgrade schema."""
    # WARNING: constraint name is None; this directive will fail as
    # rendered.  Add a name, or use a naming convention; see
    # https://alembic.sqlalchemy.org/en/latest/naming.html
    op.drop_constraint('fk_class_sessions_plan_id', 'class_sessions', type_='foreignkey')
    op.drop_column('class_sessions', 'plan_id')
    op.drop_index(op.f('ix_class_plan_items_plan_id'), table_name='class_plan_items')
    op.drop_table('class_plan_items')
    op.drop_index(op.f('ix_class_plans_teacher_id'), table_name='class_plans')
    op.drop_table('class_plans')
    op.drop_table('exercises')
