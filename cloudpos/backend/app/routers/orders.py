from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import ALL, COUNTER, KITCHEN, TAKE_ORDERS, tenant_db
from ..models import Account, DiningTable, MenuCategory, MenuItem, Order, OrderLine, Tenant, User
from ..realtime import hub
from ..schemas import (
    OrderIn,
    OrderOut,
    PayIn,
    ShiftSummary,
    StatusIn,
    TenantConfig,
)
from ..services import shift_orders, shift_summary, to_out

router = APIRouter(prefix="/api/t/{tenant}", tags=["negocio"])

READ = tenant_db(*ALL)
WRITE_ORDERS = tenant_db(*TAKE_ORDERS)
WRITE_COUNTER = tenant_db(*COUNTER)

# Cada ticket solo avanza un paso: recibido → en preparación → listo → entregado.
# Entregar NO cierra nada: la cuenta de la mesa sigue abierta hasta que caja la cobra.
NEXT_STATUS = {"received": "preparing", "preparing": "ready", "ready": "delivered"}


@router.get("/config", response_model=TenantConfig)
async def config(tenant: str, session: AsyncSession = Depends(READ)):
    name = await session.scalar(select(Tenant.name).where(Tenant.id == tenant))
    tables = (await session.scalars(select(DiningTable.name).order_by(DiningTable.position))).all()
    items = (await session.scalars(select(MenuItem).where(MenuItem.active).order_by(MenuItem.position))).all()
    cats = (await session.scalars(select(MenuCategory).order_by(MenuCategory.position))).all()
    return TenantConfig(
        id=tenant,
        name=name or tenant,
        tables=list(tables),
        categories=[dict(id=c.id, name=c.name, station=c.station) for c in cats],  # type: ignore[misc]
        menu=[dict(id=i.id, name=i.name, price=i.price_cents, category=i.category, station=i.station) for i in items],  # type: ignore[misc]
    )


@router.get("/orders", response_model=list[OrderOut])
async def list_orders(tenant: str, session: AsyncSession = Depends(READ)):
    return [to_out(o) for o in await shift_orders(session)]


@router.post("/orders", response_model=list[OrderOut], status_code=201)
async def create_round(tenant: str, body: OrderIn, session: AsyncSession = Depends(WRITE_ORDERS)):
    """Una ronda de la mesa. Se añade a la cuenta abierta de la mesa (o la abre) y se divide en un
    ticket por estación: cocina y barra reciben solo lo suyo."""
    if await session.scalar(select(DiningTable.id).where(DiningTable.name == body.table)) is None:
        raise HTTPException(422, f"La mesa «{body.table}» no existe en este negocio")

    # El cliente solo envía producto y cantidad; nombre, precio y estación salen siempre de la carta.
    wanted: dict[str, int] = {}
    for line in body.lines:
        wanted[line.itemId] = wanted.get(line.itemId, 0) + line.qty
    items = {i.id: i for i in (await session.scalars(select(MenuItem).where(MenuItem.id.in_(wanted), MenuItem.active))).all()}
    unknown = sorted(set(wanted) - set(items))
    if unknown:
        raise HTTPException(422, f"Productos que no están disponibles en la carta: {', '.join(unknown)}")

    now = datetime.now(timezone.utc)
    uid, uname = await _actor(session)
    # Cuenta abierta de la mesa: se crea si no existe (el índice único evita duplicados si dos camareros piden a la vez).
    await session.execute(
        text(
            """INSERT INTO accounts (tenant_id, table_name, opened_at) VALUES (:t, :m, :n)
               ON CONFLICT (tenant_id, table_name) WHERE paid_at IS NULL DO NOTHING"""
        ),
        {"t": tenant, "m": body.table, "n": now},
    )
    account = await session.scalar(
        select(Account).where(Account.table_name == body.table, Account.paid_at.is_(None)).with_for_update()
    )
    if account is None:  # cobrada justo en este instante: reintentar abre una cuenta nueva
        raise HTTPException(409, "La cuenta de la mesa acaba de cerrarse; vuelve a enviar el pedido")

    by_station: dict[str, list[str]] = {}
    for item_id in wanted:
        by_station.setdefault(items[item_id].station, []).append(item_id)

    note = (body.note or "").strip() or None
    orders: list[Order] = []
    for station in ("kitchen", "bar"):  # orden fijo: primero cocina
        ids = by_station.get(station)
        if not ids:
            continue
        number = await session.scalar(
            text(
                """INSERT INTO order_counters (tenant_id, last_number) VALUES (:t, 1)
                   ON CONFLICT (tenant_id) DO UPDATE SET last_number = order_counters.last_number + 1
                   RETURNING last_number"""
            ),
            {"t": tenant},
        )
        order = Order(
            tenant_id=tenant,
            account_id=account.id,
            number=number,
            table_name=body.table,
            station=station,
            created_by=uid,
            created_by_name=uname,
            note=note,
            status="received",
            created_at=now,
            updated_at=now,
            lines=[
                OrderLine(tenant_id=tenant, item_id=i, name=items[i].name, price_cents=items[i].price_cents, vat_percent=items[i].vat_percent, qty=wanted[i])
                for i in ids
            ],
        )
        session.add(order)
        orders.append(order)
    await session.flush()
    outs = [to_out(o) for o in orders]
    await session.commit()
    for out in outs:
        await hub.publish(tenant, {"type": "order.created", "order": out.model_dump(mode="json")})
    return outs


async def _actor(session: AsyncSession) -> tuple[int, str]:
    """Quién hace la acción (para los informes de productividad). El nombre se copia al registro."""
    uid = session.info["user_id"]
    return uid, (await session.scalar(select(User.name).where(User.id == uid))) or "—"


async def _locked_order(session: AsyncSession, number: int) -> Order:
    order = await session.scalar(select(Order).where(Order.number == number).with_for_update())
    if order is None:
        raise HTTPException(404, "Pedido no encontrado")
    return order


@router.post("/orders/{number}/status", response_model=OrderOut)
async def advance_order(tenant: str, number: int, body: StatusIn, session: AsyncSession = Depends(READ)):
    allowed = KITCHEN if body.status in ("preparing", "ready") else TAKE_ORDERS
    if session.info["role"] not in allowed:
        raise HTTPException(403, "Tu rol no puede hacer este cambio de estado")
    order = await _locked_order(session, number)
    if NEXT_STATUS.get(order.status) != body.status:
        raise HTTPException(409, f"Un pedido «{order.status}» no puede pasar a «{body.status}»")
    now = datetime.now(timezone.utc)
    uid, uname = await _actor(session)
    order.status = body.status
    order.updated_at = now
    if body.status == "preparing":
        order.preparing_at = now
    elif body.status == "ready":
        order.ready_at, order.ready_by, order.ready_by_name = now, uid, uname
    else:
        order.delivered_at, order.delivered_by, order.delivered_by_name = now, uid, uname
    out = to_out(order)
    await session.commit()
    await hub.publish(tenant, {"type": "order.updated", "order": out.model_dump(mode="json")})
    return out


@router.post("/accounts/{account_id}/pay", response_model=list[OrderOut])
async def pay_account(tenant: str, account_id: int, body: PayIn, session: AsyncSession = Depends(WRITE_COUNTER)):
    """Cobra la cuenta entera de la mesa (todas sus rondas) y la cierra. Es lo único que cierra una cuenta."""
    account = await session.scalar(select(Account).where(Account.id == account_id).with_for_update())
    if account is None:
        raise HTTPException(404, "Cuenta no encontrada")
    if account.paid_at is not None:
        raise HTTPException(409, "Esta cuenta ya está cobrada")
    now = datetime.now(timezone.utc)
    account.paid_at = now
    account.payment_method = body.method
    account.paid_by, account.paid_by_name = await _actor(session)
    orders = list((await session.scalars(select(Order).where(Order.account_id == account_id).order_by(Order.number))).all())
    for o in orders:  # copia del cobro en cada ticket: así las pantallas no necesitan cargar cuentas aparte
        o.paid_at = now
        o.payment_method = body.method
        o.updated_at = now
    outs = [to_out(o) for o in orders]
    await session.commit()
    for out in outs:
        await hub.publish(tenant, {"type": "order.updated", "order": out.model_dump(mode="json")})
    return outs


@router.get("/summary", response_model=ShiftSummary)
async def summary(tenant: str, session: AsyncSession = Depends(WRITE_COUNTER)):
    return await shift_summary(session)
