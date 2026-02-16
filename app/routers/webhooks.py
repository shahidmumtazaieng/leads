"""Kommo webhook endpoint for lead creation."""
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, Request, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.services import process_lead_whatsapp
from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


def _parse_kommo_webhook_body(body: bytes) -> dict[str, Any] | None:
    """Kommo sends x-www-form-urlencoded with key like 'leads[add]' or JSON in a field."""
    try:
        decoded = body.decode("utf-8")
        if not decoded.strip():
            return None
        if decoded.strip().startswith("{"):
            return json.loads(decoded)
        if "=" in decoded:
            from urllib.parse import parse_qs
            parsed = parse_qs(decoded, keep_blank_values=True)
            for key, value in parsed.items():
                if value:
                    raw = value[0]
                    if raw.startswith("[") or raw.startswith("{"):
                        try:
                            return json.loads(raw)
                        except json.JSONDecodeError:
                            pass
            if "leads" in parsed:
                return {"leads": {"add": [{"id": int(parsed["leads"][0])}] if parsed["leads"] else []}}
            return dict(parsed)
        return None
    except Exception as e:
        logger.warning("Failed to parse webhook body: %s", e)
        return None


def _extract_lead_ids(payload: dict[str, Any]) -> list[int]:
    """Extract lead IDs from Kommo webhook payload (lead added)."""
    lead_ids: list[int] = []

    def collect(items: Any) -> None:
        if not items:
            return
        for item in items if isinstance(items, list) else [items]:
            if isinstance(item, dict):
                lid = item.get("id")
            else:
                lid = getattr(item, "id", None)
            if lid is not None:
                lead_ids.append(int(lid))

    if "leads" in payload and isinstance(payload["leads"], dict) and "add" in payload["leads"]:
        collect(payload["leads"]["add"])
    if "add" in payload:
        collect(payload["add"])
    if "entity" in payload and isinstance(payload["entity"], dict):
        ent = payload["entity"]
        add = ent.get("add") or (ent.get("leads", {}) or {}).get("add")
        if add:
            collect(add)
    return lead_ids


@router.post("/kommo/leads")
async def kommo_lead_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Receive Kommo webhook for lead added. Processes each new lead with round-robin
    and sends first WhatsApp message. Responds 200 quickly; processing runs in background.
    """
    body = await request.body()
    payload = _parse_kommo_webhook_body(body)
    if not payload:
        return {"ok": False, "error": "Invalid or empty payload"}

    lead_ids = _extract_lead_ids(payload)
    if not lead_ids:
        return {"ok": True, "message": "No lead add events in payload", "processed": 0}

    for lead_id in lead_ids:
        background_tasks.add_task(process_lead_webhook_task, lead_id)

    return {"ok": True, "lead_ids": lead_ids, "queued": len(lead_ids)}


async def process_lead_webhook_task(kommo_lead_id: int) -> None:
    """Background task: run round-robin and send WhatsApp for one lead."""
    from app.db import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        try:
            lead_event, err = await process_lead_whatsapp(session, kommo_lead_id)
            await session.commit()
            if err:
                logger.warning("Lead %s processing failed: %s", kommo_lead_id, err)
            else:
                logger.info("Lead %s assigned to account id %s and message sent", kommo_lead_id, lead_event.assigned_account_id)
        except Exception as e:
            logger.exception("process_lead_whatsapp failed for lead %s: %s", kommo_lead_id, e)
            await session.rollback()
