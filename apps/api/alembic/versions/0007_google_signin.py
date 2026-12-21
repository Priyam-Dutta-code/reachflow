"""Google sign-in identity fields on users.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-21
"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = {
    "google_sub": sa.Column("google_sub", sa.String(), nullable=True),
    "google_linked_at": sa.Column("google_linked_at", sa.DateTime(), nullable=True),
}


def _existing_columns() -> set[str]:
    # 0001 builds fresh databases from current model metadata, so a brand-new
    # install already has these columns; only pre-0007 databases need ALTERs.
    inspector = sa.inspect(op.get_bind())
    return {c["name"] for c in inspector.get_columns("users")}


def _existing_indexes() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {i["name"] for i in inspector.get_indexes("users")}


def upgrade() -> None:
    existing = _existing_columns()
    for name, column in _COLUMNS.items():
        if name not in existing:
            op.add_column("users", column)
    indexes = _existing_indexes()
    if "uq_users_google_sub" not in indexes and "ix_users_google_sub" not in indexes:
        # Unique when set; NULLs (password-only accounts) never collide in
        # Postgres or SQLite. (Fresh installs already get the model's
        # ix_users_google_sub unique index from 0001 metadata.)
        op.create_index("uq_users_google_sub", "users", ["google_sub"], unique=True)


def downgrade() -> None:
    indexes = _existing_indexes()
    for name in ("uq_users_google_sub", "ix_users_google_sub"):
        if name in indexes:
            op.drop_index(name, table_name="users")
    existing = _existing_columns()
    for name in _COLUMNS:
        if name in existing:
            op.drop_column("users", name)
