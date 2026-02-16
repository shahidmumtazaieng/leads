"""Manual trigger for lead processing (testing and reprocessing)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from app.db import get_db
from app.services import process_lead_whatsapp
from app.kommo_client import KommoAuthError

router = APIRouter(prefix="/leads", tags=["leads"])


class ProcessLeadResponse(BaseModel):
    kommo_lead_id: int
    status: str
    assigned_account_id: int | None
    error_message: str | None


@router.post("/{kommo_lead_id}/process", response_model=ProcessLeadResponse)
async def process_lead_manually(
    kommo_lead_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    Manually trigger round-robin assignment and first WhatsApp message for a lead.
    Useful for testing or reprocessing. Idempotent: already-processed leads return current status.
    """
    try:
        lead_event, error_message = await process_lead_whatsapp(db, kommo_lead_id)
    except KommoAuthError as e:
        raise HTTPException(
            status_code=503,
            detail={
                "error": "kommo_auth_failed",
                "message": str(e),
                "hint": "Re-authorize the app in Kommo and set KOMMO_REFRESH_TOKEN in .env.",
            },
        ) from e
    return ProcessLeadResponse(
        kommo_lead_id=kommo_lead_id,
        status=lead_event.status,
        assigned_account_id=lead_event.assigned_account_id,
        error_message=error_message,
    )
