import secrets

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import SessionLocal
from ..deps import current_user_id
from ..models import Membership, Tenant, User
from ..schemas import AuthOut, LoginIn, MembershipOut, MeOut, RegisterIn, UserOut
from ..security import create_token, hash_password, login_limiter, slugify, verify_password

router = APIRouter(prefix="/api/auth", tags=["acceso"])

STARTER_TABLES = ["Mesa 1", "Mesa 2", "Mesa 3", "Mesa 4"]
STARTER_CATEGORIES = [("entrantes", "Entrantes", "kitchen"), ("principales", "Principales", "kitchen"), ("bebidas", "Bebidas", "bar"), ("postres", "Postres", "kitchen")]
STARTER_MENU = [
    ("agua", "Agua", 200, "bebidas"),
    ("refresco", "Refresco", 280, "bebidas"),
    ("racion", "Ración para compartir", 850, "entrantes"),
    ("plato-del-dia", "Plato del día", 1200, "principales"),
    ("postre-casa", "Postre de la casa", 450, "postres"),
]


async def me_payload(session: AsyncSession, user: User) -> MeOut:
    rows = (
        await session.execute(
            select(Membership.tenant_id, Tenant.name, Membership.role)
            .join(Tenant, Tenant.id == Membership.tenant_id)
            .where(Membership.user_id == user.id)
            .order_by(Tenant.name)
        )
    ).all()
    return MeOut(
        user=UserOut(id=user.id, name=user.name, email=user.email),
        memberships=[MembershipOut(tenantId=t, tenantName=n, role=r) for t, n, r in rows],
    )


async def create_business(session: AsyncSession, name: str, owner_id: int) -> str:
    """Crea el negocio con su contador, mesas y carta iniciales. Dentro de la transacción del llamante."""
    base = slugify(name)
    for attempt in range(6):
        slug = base if attempt == 0 else f"{base}-{secrets.token_hex(2)}"
        if await session.scalar(select(Tenant.id).where(Tenant.id == slug)) is None:
            break
    else:
        raise HTTPException(409, "No se pudo generar un identificador para el negocio. Prueba con otro nombre")
    session.add(Tenant(id=slug, name=name))
    await session.flush()
    session.add(Membership(user_id=owner_id, tenant_id=slug, role="owner"))
    await session.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": slug})
    await session.execute(text("INSERT INTO order_counters (tenant_id) VALUES (:t)"), {"t": slug})
    for i, t in enumerate(STARTER_TABLES):
        await session.execute(
            text("INSERT INTO dining_tables (tenant_id, name, position) VALUES (:t, :n, :p)"),
            {"t": slug, "n": t, "p": i + 1},
        )
    station_of = {cid: st for cid, _, st in STARTER_CATEGORIES}
    for i, (cid, cname, st) in enumerate(STARTER_CATEGORIES):
        await session.execute(
            text("INSERT INTO menu_categories (tenant_id, id, name, station, position) VALUES (:t, :i, :n, :s, :p)"),
            {"t": slug, "i": cid, "n": cname, "s": st, "p": i + 1},
        )
    for i, (mid, mname, price, cat) in enumerate(STARTER_MENU):
        await session.execute(
            text(
                "INSERT INTO menu_items (tenant_id, id, name, price_cents, category, station, position)"
                " VALUES (:t, :i, :n, :pr, :c, :s, :p)"
            ),
            {"t": slug, "i": mid, "n": mname, "pr": price, "c": cat, "s": station_of[cat], "p": i + 1},
        )
    return slug


@router.post("/register", response_model=AuthOut, status_code=201)
async def register(body: RegisterIn):
    """Alta de un negocio nuevo y de su propietario."""
    email = body.email.strip()
    async with SessionLocal() as session:
        try:
            user = User(email=email, name=body.name.strip(), password_hash=await hash_password(body.password))
            session.add(user)
            await session.flush()
            await create_business(session, body.businessName.strip(), user.id)
            await session.commit()
        except IntegrityError:
            await session.rollback()
            raise HTTPException(409, "Ya existe una cuenta con ese correo")
        payload = await me_payload(session, user)
    return AuthOut(**payload.model_dump(), token=create_token(user.id))


@router.post("/login", response_model=AuthOut)
async def login(body: LoginIn, request: Request):
    email = body.email.strip().lower()
    key = f"{email}|{request.client.host if request.client else '-'}"
    if login_limiter.blocked(key):
        raise HTTPException(429, "Demasiados intentos. Espera unos minutos y vuelve a probar")
    async with SessionLocal() as session:
        user = await session.scalar(select(User).where(text("lower(users.email) = :e")).params(e=email))
        ok = await verify_password(user.password_hash if user else None, body.password)
        if not ok or user is None:
            login_limiter.fail(key)
            raise HTTPException(401, "Correo o contraseña incorrectos")
        login_limiter.reset(key)
        payload = await me_payload(session, user)
    return AuthOut(**payload.model_dump(), token=create_token(user.id))


@router.get("/me", response_model=MeOut)
async def me(user_id: int = Depends(current_user_id)):
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise HTTPException(401, "La sesión ha caducado. Vuelve a iniciar sesión")
        return await me_payload(session, user)
