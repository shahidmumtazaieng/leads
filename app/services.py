"""Business logic: round-robin assignment and Kommo WhatsApp first message."""
import logging
from datetime import datetime
from typing import Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import WhatsAppAccount, RoundRobinState, LeadEvent
from app.kommo_client import KommoClient
from app.config import settings

logger = logging.getLogger(__name__)


async def get_next_account_for_lead(session: AsyncSession) -> WhatsAppAccount | None:
    """
    Return the next WhatsApp account using round-robin. Updates global state.
    Ensures no two consecutive leads get the same account (cycle 1..N).
    """
    result = await session.execute(
        select(WhatsAppAccount).where(WhatsAppAccount.is_active).order_by(WhatsAppAccount.sort_order, WhatsAppAccount.id)
    )
    accounts: list[WhatsAppAccount] = list(result.scalars().all())
    if not accounts:
        return None

    row = await session.execute(
        select(RoundRobinState).where(RoundRobinState.id == 1).with_for_update()
    )
    state = row.scalar_one_or_none()
    if not state:
        state = RoundRobinState(id=1, last_assigned_index=0, total_leads_processed=0)
        session.add(state)
        await session.flush()

    next_index = state.last_assigned_index % len(accounts)
    state.last_assigned_index += 1
    state.total_leads_processed += 1
    state.updated_at = datetime.utcnow()
    await session.flush()

    return accounts[next_index]


async def get_lead_event_by_kommo_lead_id(session: AsyncSession, kommo_lead_id: int) -> LeadEvent | None:
    """Return existing lead event if we already processed this lead (idempotency)."""
    result = await session.execute(select(LeadEvent).where(LeadEvent.kommo_lead_id == kommo_lead_id))
    return result.scalar_one_or_none()


async def process_lead_whatsapp(
    session: AsyncSession,
    kommo_lead_id: int,
    first_message: str | None = None,
) -> Tuple[LeadEvent, str | None]:
    """
    Assign round-robin account to lead, send first WhatsApp message via Kommo.
    Returns (LeadEvent, error_message). error_message is None on success.
    """
    message = first_message or settings.whatsapp_first_message
    client = KommoClient()

    existing = await get_lead_event_by_kommo_lead_id(session, kommo_lead_id)
    if existing:
        if existing.status == "sent":
            return existing, None
        if existing.status == "failed":
            return existing, existing.error_message or "Previously failed"

    account = await get_next_account_for_lead(session)
    if not account:
        lead_event = LeadEvent(
            kommo_lead_id=kommo_lead_id,
            status="failed",
            error_message="No active WhatsApp accounts in pool",
        )
        session.add(lead_event)
        await session.flush()
        return lead_event, lead_event.error_message

    lead_event = LeadEvent(
        kommo_lead_id=kommo_lead_id,
        assigned_account_id=account.id,
        status="pending",
    )
    session.add(lead_event)
    await session.flush()

    lead_data = await client.get_lead(kommo_lead_id)
    if not lead_data:
        lead_event.status = "failed"
        lead_event.error_message = "Lead not found in Kommo"
        lead_event.processed_at = datetime.utcnow()
        return lead_event, lead_event.error_message

    embedded = lead_data.get("_embedded") or {}
    contacts = embedded.get("contacts") or []
    if not contacts:
        lead_event.status = "failed"
        lead_event.error_message = "Lead has no linked contact"
        lead_event.processed_at = datetime.utcnow()
        return lead_event, lead_event.error_message

    contact_id = contacts[0].get("id") if isinstance(contacts[0], dict) else getattr(contacts[0], "id", None)
    if not contact_id:
        lead_event.status = "failed"
        lead_event.error_message = "Could not get contact id from lead"
        lead_event.processed_at = datetime.utcnow()
        return lead_event, lead_event.error_message

    lead_event.kommo_contact_id = contact_id

    scope_id = account.kommo_scope_id
    chat_id = await client.create_chat(scope_id, contact_id)
    if not chat_id:
        lead_event.status = "failed"
        lead_event.error_message = "Failed to create chat in Kommo"
        lead_event.processed_at = datetime.utcnow()
        return lead_event, lead_event.error_message

    linked = await client.link_chat_to_contact(str(chat_id), contact_id)
    if not linked:
        logger.warning("link_chat_to_contact failed for lead %s, continuing to send", kommo_lead_id)

    sent = await client.send_message(scope_id, str(chat_id), message)
    if not sent:
        lead_event.status = "failed"
        lead_event.error_message = "Failed to send WhatsApp message"
        lead_event.processed_at = datetime.utcnow()
        return lead_event, lead_event.error_message

    lead_event.status = "sent"
    lead_event.processed_at = datetime.utcnow()
    return lead_event, None
