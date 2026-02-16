"""Initial schema: whatsapp_accounts, round_robin_state, lead_events.

Revision ID: 001
Revises:
Create Date: 2025-02-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_accounts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("kommo_scope_id", sa.String(length=128), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_whatsapp_accounts_kommo_scope_id"), "whatsapp_accounts", ["kommo_scope_id"], unique=True)
    op.create_index(op.f("ix_whatsapp_accounts_name"), "whatsapp_accounts", ["name"], unique=False)

    op.create_table(
        "round_robin_state",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("last_assigned_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_leads_processed", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("INSERT INTO round_robin_state (id, last_assigned_index, total_leads_processed) VALUES (1, 0, 0)")

    op.create_table(
        "lead_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("kommo_lead_id", sa.BigInteger(), nullable=False),
        sa.Column("kommo_contact_id", sa.BigInteger(), nullable=True),
        sa.Column("assigned_account_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("kommo_lead_id", name="uq_lead_events_kommo_lead_id"),
        sa.ForeignKeyConstraint(["assigned_account_id"], ["whatsapp_accounts.id"], ondelete="SET NULL"),
    )
    op.create_index(op.f("ix_lead_events_kommo_lead_id"), "lead_events", ["kommo_lead_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_lead_events_kommo_lead_id"), table_name="lead_events")
    op.drop_table("lead_events")
    op.drop_table("round_robin_state")
    op.drop_index(op.f("ix_whatsapp_accounts_name"), table_name="whatsapp_accounts")
    op.drop_index(op.f("ix_whatsapp_accounts_kommo_scope_id"), table_name="whatsapp_accounts")
    op.drop_table("whatsapp_accounts")
