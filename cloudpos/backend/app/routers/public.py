from fastapi import APIRouter
from sqlalchemy import text

from ..db import SessionLocal
from ..realtime import hub

router = APIRouter(prefix="/api", tags=["general"])


@router.get("/health")
async def health():
    async with SessionLocal() as session:
        await session.execute(text("SELECT 1"))
    return {"status": "ok", "realtime": hub.mode}
