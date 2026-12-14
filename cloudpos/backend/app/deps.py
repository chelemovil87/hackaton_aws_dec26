from typing import AsyncIterator

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .db import SessionLocal, TenantNotFound, tenant_scope
from .models import Membership
from .security import InvalidToken, decode_token

# Qué puede hacer cada rol
ALL = ("owner", "admin", "waiter", "kitchen", "cashier")
ADMINS = ("owner", "admin")
TAKE_ORDERS = ("owner", "admin", "waiter", "cashier")
KITCHEN = ("owner", "admin", "kitchen")
COUNTER = ("owner", "admin", "cashier")

bearer = HTTPBearer(auto_error=False)


async def current_user_id(creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> int:
    if creds is None:
        raise HTTPException(401, "Inicia sesión para continuar", headers={"WWW-Authenticate": "Bearer"})
    try:
        return decode_token(creds.credentials)
    except InvalidToken:
        raise HTTPException(401, "La sesión ha caducado. Vuelve a iniciar sesión", headers={"WWW-Authenticate": "Bearer"})


async def role_in(user_id: int, tenant: str) -> str | None:
    async with SessionLocal() as session:
        return await session.scalar(
            select(Membership.role).where(Membership.user_id == user_id, Membership.tenant_id == tenant)
        )


def tenant_db(*roles: str):
    """Exige sesión iniciada, pertenencia al negocio de la URL y uno de los roles indicados.
    Un negocio ajeno o inexistente responde 403 igual, para no revelar qué negocios existen."""

    async def dep(tenant: str, user_id: int = Depends(current_user_id)) -> AsyncIterator[AsyncSession]:
        role = await role_in(user_id, tenant)
        if role is None or (roles and role not in roles):
            raise HTTPException(403, "No tienes permiso para esto en este negocio")
        try:
            async with tenant_scope(tenant) as session:
                session.info["role"] = role
                session.info["user_id"] = user_id
                yield session
        except TenantNotFound:
            raise HTTPException(404, "Negocio no encontrado")

    return dep
