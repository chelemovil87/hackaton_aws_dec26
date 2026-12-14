"""Registro de empleados: quién está en sala, cocina, caja, de descanso o fuera, y el historial de fichajes."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import ADMINS, ALL, tenant_db
from ..models import Membership, Shift, User
from ..schemas import PresenceIn, PresenceOut, ShiftOut

router = APIRouter(prefix="/api/t/{tenant}", tags=["equipo"])

anyone = tenant_db(*ALL)
admin_db = tenant_db(*ADMINS)


def _ms(dt: datetime | None) -> int | None:
    return int(dt.timestamp() * 1000) if dt else None


async def presence_board(session: AsyncSession, tenant: str) -> list[PresenceOut]:
    open_shift = select(Shift.user_id, Shift.area, Shift.started_at).where(Shift.ended_at.is_(None)).subquery()
    rows = (
        await session.execute(
            select(User.id, User.name, Membership.role, open_shift.c.area, open_shift.c.started_at)
            .join(Membership, Membership.user_id == User.id)
            .outerjoin(open_shift, open_shift.c.user_id == User.id)
            .where(Membership.tenant_id == tenant)
            .order_by(User.name)
        )
    ).all()
    return [PresenceOut(userId=i, name=n, role=r, area=a, since=_ms(s)) for i, n, r, a, s in rows]


async def apply_presence(session: AsyncSession, tenant: str, user_id: int, area: str, actor_id: int) -> None:
    """Cierra el tramo abierto (si lo hay) y abre uno nuevo en `area`; 'out' solo cierra."""
    user = await session.get(User, user_id)
    if user is None:
        raise HTTPException(404, "Persona no encontrada")
    current = await session.scalar(
        select(Shift).where(Shift.user_id == user_id, Shift.ended_at.is_(None)).with_for_update()
    )
    if current is not None:
        if current.area == area:
            return
        current.ended_at = datetime.now(timezone.utc)
        await session.flush()
    if area != "out":
        session.add(
            Shift(
                tenant_id=tenant, user_id=user_id, user_name=user.name, area=area,
                started_at=datetime.now(timezone.utc), set_by=actor_id,
            )
        )


async def _commit_and_board(session: AsyncSession, tenant: str) -> list[PresenceOut]:
    """Devuelve el tablero ya con el cambio. Se consulta ANTES del commit: al terminar la transacción
    se pierde el negocio activo (app.tenant_id) y RLS ocultaría los fichajes."""
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "El cambio coincidió con otro. Inténtalo de nuevo")
    board = await presence_board(session, tenant)
    await session.commit()
    return board


@router.get("/presence", response_model=list[PresenceOut])
async def presence(tenant: str, session: AsyncSession = Depends(anyone)):
    return await presence_board(session, tenant)


@router.post("/presence/me", response_model=list[PresenceOut])
async def set_my_presence(tenant: str, body: PresenceIn, session: AsyncSession = Depends(anyone)):
    me = session.info["user_id"]
    await apply_presence(session, tenant, me, body.area, me)
    return await _commit_and_board(session, tenant)


@router.post("/admin/presence/{user_id}", response_model=list[PresenceOut])
async def set_presence_of(tenant: str, user_id: int, body: PresenceIn, session: AsyncSession = Depends(admin_db)):
    is_member = await session.scalar(
        select(Membership.user_id).where(Membership.user_id == user_id, Membership.tenant_id == tenant)
    )
    if is_member is None:
        raise HTTPException(404, "Esa persona no pertenece a este negocio")
    await apply_presence(session, tenant, user_id, body.area, session.info["user_id"])
    return await _commit_and_board(session, tenant)


@router.get("/admin/attendance", response_model=list[ShiftOut])
async def attendance(tenant: str, days: int = Query(14, ge=1, le=90), session: AsyncSession = Depends(admin_db)):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    shifts = (
        await session.scalars(
            select(Shift).where(Shift.started_at >= since).order_by(Shift.started_at.desc()).limit(2000)
        )
    ).all()
    return [
        ShiftOut(
            id=s.id, userId=s.user_id, name=s.user_name, area=s.area,  # type: ignore[arg-type]
            startedAt=_ms(s.started_at), endedAt=_ms(s.ended_at),  # type: ignore[arg-type]
        )
        for s in shifts
    ]
