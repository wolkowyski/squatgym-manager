"""declaración jurada de salud (diseño 2026, actor Alumno)

Revision ID: a001bb6097c3
Revises: b7d2e4a91c10
Create Date: 2026-12-01 18:25:44.389190

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a001bb6097c3'
down_revision: Union[str, Sequence[str], None] = 'b7d2e4a91c10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('health_declarations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('member_id', sa.Integer(), nullable=False),
    sa.Column('submitted_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('answers', sa.JSON(), nullable=False),
    sa.Column('details', sa.Text(), nullable=True),
    sa.Column('emergency_contact', sa.String(length=120), nullable=False),
    sa.Column('emergency_phone', sa.String(length=30), nullable=False),
    sa.Column('signature', sa.String(length=120), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.ForeignKeyConstraint(['member_id'], ['members.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_health_declarations_member_id'), 'health_declarations', ['member_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_health_declarations_member_id'), table_name='health_declarations')
    op.drop_table('health_declarations')
