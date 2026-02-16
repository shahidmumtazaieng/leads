"""SQLAlchemy models for round-robin and Kommo integration."""
from datetime import datetime
from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Text, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db import Base


class WhatsAppAccount(Base):
    """WhatsApp (Lite) account connected to Kommo - one row per channel/scope."""

    __tablename__ = "whatsapp_accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    kommo_scope_id: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"WhatsAppAccount(id={self.id}, name={self.name!r}, scope_id={self.kommo_scope_id!r})"


class RoundRobinState(Base):
    """Single row: global round-robin counter (which account index is next)."""

    __tablename__ = "round_robin_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    last_assigned_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_leads_processed: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow
    )


class LeadEvent(Base):
    """Log of lead webhook events for idempotency and auditing."""

    __tablename__ = "lead_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kommo_lead_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    kommo_contact_id: Mapped[int] = mapped_column(BigInteger, nullable=True)
    assigned_account_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("whatsapp_accounts.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (UniqueConstraint("kommo_lead_id", name="uq_lead_events_kommo_lead_id"),)
