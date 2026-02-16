"""FastAPI application: round-robin WhatsApp distribution for Kommo CRM."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import webhooks, accounts, leads

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Lead Automation – Round-Robin WhatsApp",
    description="Round-robin distribution of WhatsApp Lite accounts for Kommo CRM. "
    "New leads receive the first message from the next account in the pool.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(webhooks.router)
app.include_router(accounts.router, prefix=settings.api_prefix)
app.include_router(leads.router, prefix=settings.api_prefix)


@app.get("/")
async def root():
    return {
        "service": "lead-automation",
        "docs": "/docs",
        "webhook": "POST /webhooks/kommo/leads",
        "accounts": f"{settings.api_prefix}/accounts",
    }


@app.get("/health")
async def health():
    return {"status": "ok"}
