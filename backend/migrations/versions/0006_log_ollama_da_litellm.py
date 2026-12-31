"""log chiavi ollama: accessi importati da LiteLLM

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-31
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = '0006'
down_revision: Union[str, Sequence[str], None] = '0005'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'ollama_keys_log',
        sa.Column('via_litellm', sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column('ollama_keys_log', sa.Column('litellm_request_hash', sa.String(64), nullable=True))
    op.add_column('ollama_keys_log', sa.Column('prompt_tokens', sa.Integer(), nullable=True))
    op.add_column('ollama_keys_log', sa.Column('completion_tokens', sa.Integer(), nullable=True))
    op.add_column('ollama_keys_log', sa.Column('duration_ms', sa.Integer(), nullable=True))
    op.create_index(
        'uq_ollama_keys_log_litellm_request_hash', 'ollama_keys_log', ['litellm_request_hash'], unique=True
    )
    op.create_index('ix_ollama_keys_log_key_id_created_at', 'ollama_keys_log', ['key_id', 'created_at'])


def downgrade() -> None:
    op.drop_index('ix_ollama_keys_log_key_id_created_at', table_name='ollama_keys_log')
    op.drop_index('uq_ollama_keys_log_litellm_request_hash', table_name='ollama_keys_log')
    for column in ('duration_ms', 'completion_tokens', 'prompt_tokens', 'litellm_request_hash', 'via_litellm'):
        op.drop_column('ollama_keys_log', column)
