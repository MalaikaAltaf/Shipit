"""Add scenarios table and v4 sandbox/discovery fields

Revision ID: a1b2c3d4e5f6
Revises: e0c95a25ba64
Create Date: 2026-12-22 13:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b2c3d4e5f6'
down_revision: Union[str, Sequence[str], None] = 'e0c95a25ba64'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'scenarios',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('slug', sa.Text(), nullable=False),
        sa.Column('source', sa.Text(), nullable=False, server_default='curated'),
        sa.Column('track', sa.Text(), nullable=False, server_default='api_design'),
        sa.Column('difficulty', sa.Text(), nullable=False, server_default='junior'),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('public_description', sa.Text(), nullable=False),
        sa.Column('starter_code', sa.Text(), nullable=False),
        sa.Column('public_tests', sa.Text(), nullable=False),
        sa.Column('hidden_tests', sa.Text(), nullable=False),
        sa.Column('hidden_constraints', sa.JSON(), nullable=False),
        sa.Column('non_goals', sa.JSON(), nullable=False),
        sa.Column('clarification_hints', sa.JSON(), nullable=False),
        sa.Column('rubric_config', sa.JSON(), nullable=False),
        sa.Column('verified', sa.Boolean(), nullable=False, server_default=sa.text('true')),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )

    op.add_column('tickets', sa.Column('scenario_id', sa.UUID(), nullable=True))
    op.add_column('tickets', sa.Column('discovered_constraints', sa.JSON(), nullable=False, server_default='[]'))
    op.create_foreign_key('fk_tickets_scenario_id', 'tickets', 'scenarios', ['scenario_id'], ['id'])

    op.alter_column('submissions', 'openapi_spec', existing_type=sa.JSON(), nullable=True)
    op.add_column('submissions', sa.Column('pipeline_stage', sa.Text(), nullable=False, server_default='queued'))
    op.add_column('submissions', sa.Column('execution_output', sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column('submissions', 'execution_output')
    op.drop_column('submissions', 'pipeline_stage')
    op.alter_column('submissions', 'openapi_spec', existing_type=sa.JSON(), nullable=False)

    op.drop_constraint('fk_tickets_scenario_id', 'tickets', type_='foreignkey')
    op.drop_column('tickets', 'discovered_constraints')
    op.drop_column('tickets', 'scenario_id')

    op.drop_table('scenarios')
