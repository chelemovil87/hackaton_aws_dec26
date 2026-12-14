from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from .config import settings

engine = create_async_engine(settings.database_url, pool_size=10, max_overflow=10, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class TenantNotFound(Exception):
    pass


@asynccontextmanager
async def tenant_scope(tenant: str) -> AsyncIterator[AsyncSession]:
    """Abre una sesión cuya transacción solo ve las filas de `tenant` (Row-Level Security).

    set_config(..., true) vale solo para la transacción en curso: al hacer commit o rollback
    el inquilino activo desaparece y no se puede filtrar a otra petición del pool.
    """
    async with SessionLocal() as session:
        await session.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
        found = await session.scalar(text("SELECT 1 FROM tenants WHERE id = :t"), {"t": tenant})
        if found is None:
            raise TenantNotFound(tenant)
        yield session
