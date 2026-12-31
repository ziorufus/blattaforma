"""allinea vincoli ollama

slug e user_id erano state aggiunte con ALTER TABLE ai database già esistenti,
senza i vincoli presenti nei modelli (NOT NULL/UNIQUE su slug, ON DELETE SET
NULL su user_id). Le tabelle vengono ricreate con la definizione completa
(copy_from), così il risultato è lo stesso qualunque sia lo stato di partenza.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-31
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0003'
down_revision: Union[str, Sequence[str], None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    metadata = sa.MetaData()
    sa.Table('users', metadata, sa.Column('id', sa.Integer(), primary_key=True))
    machines = sa.Table(
        'ollama_machines',
        metadata,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('slug', sa.String(length=255), nullable=False),
        sa.Column('ip_address', sa.String(length=255), nullable=False),
        sa.Column('api_key_read', sa.String(length=512), nullable=False),
        sa.Column('api_key_write', sa.String(length=512), nullable=True),
        sa.Column('os', sa.String(length=20), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    keys = sa.Table(
        'ollama_keys',
        metadata,
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('value', sa.String(length=512), nullable=False),
        sa.Column('all_machines', sa.Boolean(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('use_litellm', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    for table in (machines, keys):
        with op.batch_alter_table(table.name, copy_from=table, recreate='always'):
            pass


def downgrade() -> None:
    # I vincoli più stretti sono compatibili anche con la versione precedente.
    pass
