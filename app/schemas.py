"""Pydantic schemas for API and internal use."""
from datetime import datetime
from pydantic import BaseModel, Field


class WhatsAppAccountCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    kommo_scope_id: str = Field(..., min_length=1, max_length=128)
    sort_order: int = Field(default=0, ge=0)
    is_active: bool = True


class WhatsAppAccountUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    kommo_scope_id: str | None = Field(None, min_length=1, max_length=128)
    sort_order: int | None = Field(None, ge=0)
    is_active: bool | None = None


class WhatsAppAccountResponse(BaseModel):
    id: int
    name: str
    kommo_scope_id: str
    sort_order: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RoundRobinStateResponse(BaseModel):
    last_assigned_index: int
    total_leads_processed: int
    updated_at: datetime

    class Config:
        from_attributes = True


class KommoWebhookLead(BaseModel):
    """Minimal lead payload from Kommo webhook (entity.add)."""
    id: int
    name: str | None = None
    status_id: int | None = None
    pipeline_id: int | None = None
    _embedded: dict | None = None
