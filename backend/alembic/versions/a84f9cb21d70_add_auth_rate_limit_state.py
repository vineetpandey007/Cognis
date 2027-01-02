"""add database-backed auth rate limits and OTP resend state

Revision ID: a84f9cb21d70
Revises: 5e1c2a94b7d0
Create Date: 2027-01-02 16:15:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a84f9cb21d70"
down_revision: Union[str, None] = "5e1c2a94b7d0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "auth_rate_limits",
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("key_hash"),
    )
    op.create_index(
        "ix_auth_rate_limits_window_started_at",
        "auth_rate_limits",
        ["window_started_at"],
    )
    op.create_table(
        "otp_resend_cooldowns",
        sa.Column("key_hash", sa.String(length=64), nullable=False),
        sa.Column("next_allowed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key_hash"),
    )
    op.create_index(
        "ix_otp_resend_cooldowns_next_allowed_at",
        "otp_resend_cooldowns",
        ["next_allowed_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_otp_resend_cooldowns_next_allowed_at",
        table_name="otp_resend_cooldowns",
    )
    op.drop_table("otp_resend_cooldowns")
    op.drop_index(
        "ix_auth_rate_limits_window_started_at",
        table_name="auth_rate_limits",
    )
    op.drop_table("auth_rate_limits")
