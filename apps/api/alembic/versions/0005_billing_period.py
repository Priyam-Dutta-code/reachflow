"""Billing-period start for monthly quota/credit allowances.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-20
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _has_column() -> bool:
    # 0001 builds fresh databases from current model metadata, so a brand-new
    # install already has this column; only pre-0005 databases need the ALTER.
    inspector = sa.inspect(op.get_bind())
    return "billing_period_start" in {c["name"] for c in inspector.get_columns("users")}


def upgrade() -> None:
    if not _has_column():
        op.add_column("users", sa.Column("billing_period_start", sa.DateTime(), nullable=True))
    # Existing accounts start their current allowance window at account creation;
    # ensure_product_profile rolls it forward (and resets usage) on next request
    # if that is already more than 30 days ago.
    op.execute("UPDATE users SET billing_period_start = created_at WHERE billing_period_start IS NULL")


def downgrade() -> None:
    if _has_column():
        op.drop_column("users", "billing_period_start")
