"""Kommo CRM API client: OAuth, leads, chats, and messaging."""
import logging
from typing import Any

import httpx
from app.config import settings

logger = logging.getLogger(__name__)


class KommoAuthError(Exception):
    """Raised when Kommo OAuth fails (e.g. 401: invalid or expired refresh token)."""

    def __init__(self, message: str, status_code: int | None = None, response_body: str | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body

KOMMO_OAUTH_URL = "https://{subdomain}.kommo.com/oauth2/access_token"
KOMMO_API_BASE = "https://{subdomain}.kommo.com/api/v4"
AMOJO_BASE = "https://amojo.kommo.com/v2/origin/custom"


class KommoClient:
    """Client for Kommo API v4 and Amojo (chats) API."""

    def __init__(
        self,
        subdomain: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        refresh_token: str | None = None,
    ) -> None:
        self.subdomain = subdomain or settings.kommo_subdomain
        self.client_id = client_id or settings.kommo_client_id
        self.client_secret = client_secret or settings.kommo_client_secret
        self._refresh_token = refresh_token or settings.kommo_refresh_token
        self._access_token: str | None = None

    async def get_access_token(self) -> str:
        """Refresh and return valid access token. Raises KommoAuthError on 401/4xx."""
        if self._access_token:
            return self._access_token
        url = KOMMO_OAUTH_URL.format(subdomain=self.subdomain)
        async with httpx.AsyncClient() as client:
            r = await client.post(
                url,
                json={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "refresh_token",
                    "refresh_token": self._refresh_token,
                    "redirect_uri": settings.kommo_redirect_uri,
                },
                headers={"Content-Type": "application/json"},
            )
            if r.status_code == 401:
                body = r.text
                logger.warning("Kommo OAuth 401: %s", body)
                raise KommoAuthError(
                    "Kommo OAuth failed (401). Refresh token may be expired or invalid. "
                    "Re-authorize the app in Kommo and update KOMMO_REFRESH_TOKEN in .env.",
                    status_code=401,
                    response_body=body,
                )
            if r.status_code >= 400:
                body = r.text
                logger.warning("Kommo OAuth %s: %s", r.status_code, body)
                raise KommoAuthError(
                    f"Kommo OAuth failed ({r.status_code}). Check client_id, client_secret, redirect_uri.",
                    status_code=r.status_code,
                    response_body=body,
                )
            data = r.json()
            self._access_token = data["access_token"]
            return self._access_token

    def _api_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._access_token}", "Content-Type": "application/json"}

    async def _ensure_token(self) -> None:
        if not self._access_token:
            await self.get_access_token()

    async def get_lead(self, lead_id: int) -> dict[str, Any] | None:
        """Fetch lead by ID with embedded contacts."""
        await self._ensure_token()
        url = f"{KOMMO_API_BASE.format(subdomain=self.subdomain)}/leads"
        params = {"id": lead_id, "with": "contacts"}
        async with httpx.AsyncClient() as client:
            r = await client.get(url, params=params, headers=self._api_headers())
            if r.status_code == 204:
                return None
            r.raise_for_status()
            data = r.json()
            leads = data.get("_embedded", {}).get("leads", [])
            return leads[0] if leads else None

    async def get_contact_phone(self, contact_id: int) -> str | None:
        """Get first available phone for contact."""
        await self._ensure_token()
        url = f"{KOMMO_API_BASE.format(subdomain=self.subdomain)}/contacts"
        params = {"id": contact_id}
        async with httpx.AsyncClient() as client:
            r = await client.get(url, params=params, headers=self._api_headers())
            if r.status_code == 204:
                return None
            r.raise_for_status()
            data = r.json()
            contacts = data.get("_embedded", {}).get("contacts", [])
            if not contacts:
                return None
            contact = contacts[0]
            for cf in contact.get("custom_fields_values", []) or []:
                if cf.get("field_code") == "PHONE":
                    values = cf.get("values", [])
                    if values:
                        return values[0].get("value")
            return None

    async def create_chat(self, scope_id: str, contact_id: int) -> str | None:
        """Create a new chat for the given scope (channel) and contact. Returns chat_id."""
        await self._ensure_token()
        url = f"{AMOJO_BASE}/{scope_id}/chats"
        payload = {
            "contact_id": contact_id,
            "account_id": self.subdomain,
        }
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=self._api_headers())
            if r.status_code >= 400:
                logger.warning("create_chat response %s: %s", r.status_code, r.text)
                return None
            data = r.json()
            return data.get("id") or data.get("chat_id")

    async def link_chat_to_contact(self, chat_id: str, contact_id: int) -> bool:
        """Link existing chat to contact (CRM API)."""
        await self._ensure_token()
        url = f"{KOMMO_API_BASE.format(subdomain=self.subdomain)}/contacts/chats"
        payload = [{"chat_id": chat_id, "contact_id": contact_id}]
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=self._api_headers())
            if r.status_code >= 400:
                logger.warning("link_chat response %s: %s", r.status_code, r.text)
                return False
            return True

    async def send_message(self, scope_id: str, chat_id: str, text: str) -> bool:
        """Send text message to chat via Amojo API."""
        await self._ensure_token()
        url = f"{AMOJO_BASE}/{scope_id}"
        payload = {
            "event_type": "new_message",
            "payload": {
                "chat_id": chat_id,
                "text": text,
                "silent": True,
            },
        }
        async with httpx.AsyncClient() as client:
            r = await client.post(url, json=payload, headers=self._api_headers())
            if r.status_code >= 400:
                logger.warning("send_message response %s: %s", r.status_code, r.text)
                return False
            return True
