"""portal del socio y pago en línea (diseño 2026)

Revision ID: b7d2e4a91c10
Revises: 8c0f23329d73
Create Date: 2026-12-01 10:00:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'b7d2e4a91c10'
down_revision: Union[str, Sequence[str], None] = '8c0f23329d73'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # A portal account ("member" role) belongs to one member.
    op.add_column('users', sa.Column('member_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_users_member_id', 'users', 'members', ['member_id'], ['id'])
    op.create_unique_constraint('uq_users_member_id', 'users', ['member_id'])
    # Data returned by the financial entity for online payments (never the full card number).
    op.add_column('payments', sa.Column('transaction_id', sa.String(length=40), nullable=True))
    op.add_column('payments', sa.Column('authorization_code', sa.String(length=20), nullable=True))
    op.add_column('payments', sa.Column('card_last4', sa.String(length=4), nullable=True))
    op.create_index(op.f('ix_payments_transaction_id'), 'payments', ['transaction_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_payments_transaction_id'), table_name='payments')
    op.drop_column('payments', 'card_last4')
    op.drop_column('payments', 'authorization_code')
    op.drop_column('payments', 'transaction_id')
    op.drop_constraint('uq_users_member_id', 'users', type_='unique')
    op.drop_constraint('fk_users_member_id', 'users', type_='foreignkey')
    op.drop_column('users', 'member_id')
