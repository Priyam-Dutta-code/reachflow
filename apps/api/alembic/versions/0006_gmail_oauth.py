"""Gmail OAuth (send-only) connection fields on users.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-20
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = {
    "gmail_oauth_email": sa.Column("gmail_oauth_email", sa.String(), nullable=True),
    "gmail_oauth_refresh_token": sa.Column("gmail_oauth_refresh_token", sa.Text(), nullable=True),
    "gmail_oauth_access_token": sa.Column("gmail_oauth_access_token", sa.Text(), nullable=True),
    "gmail_oauth_access_token_expires_at": sa.Column(
        "gmail_oauth_access_token_expires_at", sa.DateTime(), nullable=True
    ),
    "gmail_oauth_scopes": sa.Column("gmail_oauth_scopes", sa.Text(), nullable=True),
    "gmail_oauth_connected_at": sa.Column("gmail_oauth_connected_at", sa.DateTime(), nullable=True),
}


def _existing_columns() -> set[str]:
    # 0001 builds fresh databases from current model metadata, so a brand-new
    # install already has these columns; only pre-0006 databases need ALTERs.
    inspector = sa.inspect(op.get_bind())
    return {c["name"] for c in inspector.get_columns("users")}


def upgrade() -> None:
    existing = _existing_columns()
    for name, column in _COLUMNS.items():
        if name not in existing:
            op.add_column("users", column)


def downgrade() -> None:
    existing = _existing_columns()
    for name in _COLUMNS:
        if name in existing:
            op.drop_column("users", name)
