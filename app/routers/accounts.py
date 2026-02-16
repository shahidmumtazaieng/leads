"""CRUD API for WhatsApp accounts and round-robin state."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.models import WhatsAppAccount, RoundRobinState
from app.schemas import (
    WhatsAppAccountCreate,
    WhatsAppAccountUpdate,
    WhatsAppAccountResponse,
    RoundRobinStateResponse,
)

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=List[WhatsAppAccountResponse])
async def list_accounts(db: AsyncSession = Depends(get_db)):
    """List all WhatsApp accounts, ordered by sort_order then id."""
    result = await db.execute(
        select(WhatsAppAccount).order_by(WhatsAppAccount.sort_order, WhatsAppAccount.id)
    )
    return list(result.scalars().all())


@router.post("", response_model=WhatsAppAccountResponse, status_code=201)
async def create_account(
    payload: WhatsAppAccountCreate,
    db: AsyncSession = Depends(get_db),
):
    """Add a WhatsApp account (Kommo scope/channel) to the pool."""
    account = WhatsAppAccount(
        name=payload.name,
        kommo_scope_id=payload.kommo_scope_id,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(account)
    await db.flush()
    await db.refresh(account)
    return account


@router.get("/state", response_model=RoundRobinStateResponse)
async def get_round_robin_state(db: AsyncSession = Depends(get_db)):
    """Get current round-robin state (last index and total leads processed)."""
    row = await db.execute(select(RoundRobinState).where(RoundRobinState.id == 1))
    state = row.scalar_one_or_none()
    if not state:
        raise HTTPException(status_code=404, detail="Round-robin state not initialized")
    return state


@router.get("/{account_id}", response_model=WhatsAppAccountResponse)
async def get_account(
    account_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get one WhatsApp account by id."""
    result = await db.execute(select(WhatsAppAccount).where(WhatsAppAccount.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    return account


@router.patch("/{account_id}", response_model=WhatsAppAccountResponse)
async def update_account(
    account_id: int,
    payload: WhatsAppAccountUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update WhatsApp account (name, scope_id, sort_order, is_active)."""
    result = await db.execute(select(WhatsAppAccount).where(WhatsAppAccount.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    if payload.name is not None:
        account.name = payload.name
    if payload.kommo_scope_id is not None:
        account.kommo_scope_id = payload.kommo_scope_id
    if payload.sort_order is not None:
        account.sort_order = payload.sort_order
    if payload.is_active is not None:
        account.is_active = payload.is_active
    await db.flush()
    await db.refresh(account)
    return account


@router.delete("/{account_id}", status_code=204)
async def delete_account(
    account_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Remove WhatsApp account from pool (soft: set inactive or hard delete)."""
    result = await db.execute(select(WhatsAppAccount).where(WhatsAppAccount.id == account_id))
    account = result.scalar_one_or_none()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")
    await db.delete(account)
    return None
