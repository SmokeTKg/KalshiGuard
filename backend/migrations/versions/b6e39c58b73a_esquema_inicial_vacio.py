"""esquema inicial vacio

Revision ID: b6e39c58b73a
Revises: 
Create Date: 2026-07-22 17:25:38.519007

"""
from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b6e39c58b73a'
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
