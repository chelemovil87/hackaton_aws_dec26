"""Panel de administración de un negocio: carta, mesas, ajustes y equipo. Solo propietario y administradores."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import ADMINS, tenant_db
from ..models import DiningTable, MenuCategory, MenuItem, Membership, Shift, Tenant, User
from ..schemas import (
    CategoryAdmin,
    CategoryIn,
    CategoryOrder,
    CategoryPatch,
    MenuItemAdmin,
    MenuItemIn,
    MenuItemPatch,
    SettingsIn,
    StaffIn,
    StaffOut,
    TableAdmin,
    TableIn,
    TenantOut,
)
from ..security import hash_password, slugify

router = APIRouter(prefix="/api/t/{tenant}/admin", tags=["administración"])
admin_db = tenant_db(*ADMINS)


def _item(i: MenuItem) -> MenuItemAdmin:
    return MenuItemAdmin(id=i.id, name=i.name, price=i.price_cents, category=i.category, station=i.station, vat=i.vat_percent, active=i.active)  # type: ignore[arg-type]


async def _category(session: AsyncSession, tenant: str, cat_id: str) -> MenuCategory:
    cat = await session.get(MenuCategory, (tenant, cat_id))
    if cat is None:
        raise HTTPException(422, "Esa categoría no existe. Créala primero en Categorías")
    return cat


async def _cat_out(session: AsyncSession, c: MenuCategory) -> CategoryAdmin:
    n = await session.scalar(select(func.count()).select_from(MenuItem).where(MenuItem.category == c.id))
    return CategoryAdmin(id=c.id, name=c.name, station=c.station, items=n or 0)  # type: ignore[arg-type]


# --- categorías de la carta ---
@router.get("/categories", response_model=list[CategoryAdmin])
async def list_categories(tenant: str, session: AsyncSession = Depends(admin_db)):
    rows = (await session.scalars(select(MenuCategory).order_by(MenuCategory.position))).all()
    return [await _cat_out(session, c) for c in rows]


@router.post("/categories", response_model=CategoryAdmin, status_code=201)
async def add_category(tenant: str, body: CategoryIn, session: AsyncSession = Depends(admin_db)):
    name = body.name.strip()
    existing = (await session.scalars(select(MenuCategory))).all()
    if any(c.name.lower() == name.lower() for c in existing):
        raise HTTPException(409, "Ya existe una categoría con ese nombre")
    base = slugify(name)
    taken = {c.id for c in existing}
    cat_id, n = base, 2
    while cat_id in taken:
        cat_id, n = f"{base}-{n}", n + 1
    pos = max((c.position for c in existing), default=0) + 1
    cat = MenuCategory(tenant_id=tenant, id=cat_id, name=name, station=body.station, position=pos)
    session.add(cat)
    await session.flush()
    out = await _cat_out(session, cat)
    await session.commit()
    return out


@router.put("/categories/order", response_model=list[CategoryAdmin])
async def reorder_categories(tenant: str, body: CategoryOrder, session: AsyncSession = Depends(admin_db)):
    rows = {c.id: c for c in (await session.scalars(select(MenuCategory))).all()}
    if sorted(body.ids) != sorted(rows):
        raise HTTPException(422, "El orden debe incluir todas las categorías, una sola vez")
    for i, cid in enumerate(body.ids):
        rows[cid].position = i + 1
    await session.flush()
    out = [await _cat_out(session, rows[cid]) for cid in body.ids]
    await session.commit()
    return out


@router.patch("/categories/{cat_id}", response_model=CategoryAdmin)
async def edit_category(tenant: str, cat_id: str, body: CategoryPatch, session: AsyncSession = Depends(admin_db)):
    cat = await session.get(MenuCategory, (tenant, cat_id))
    if cat is None:
        raise HTTPException(404, "Categoría no encontrada")
    if body.name is not None:
        name = body.name.strip()
        others = (await session.scalars(select(MenuCategory).where(MenuCategory.id != cat_id))).all()
        if any(c.name.lower() == name.lower() for c in others):
            raise HTTPException(409, "Ya existe una categoría con ese nombre")
        cat.name = name
    if body.station is not None:
        cat.station = body.station  # solo afecta a los artículos que se creen después
    await session.flush()
    out = await _cat_out(session, cat)
    await session.commit()
    return out


@router.delete("/categories/{cat_id}", status_code=204)
async def delete_category(tenant: str, cat_id: str, session: AsyncSession = Depends(admin_db)):
    cat = await session.get(MenuCategory, (tenant, cat_id))
    if cat is None:
        raise HTTPException(404, "Categoría no encontrada")
    n = await session.scalar(select(func.count()).select_from(MenuItem).where(MenuItem.category == cat_id))
    if n:
        raise HTTPException(409, f"La categoría tiene {n} artículo{'s' if n != 1 else ''}. Muévelos a otra categoría o elimínalos antes de borrarla")
    await session.delete(cat)
    await session.commit()


# --- carta ---
@router.get("/menu", response_model=list[MenuItemAdmin])
async def list_menu(tenant: str, session: AsyncSession = Depends(admin_db)):
    return [_item(i) for i in (await session.scalars(select(MenuItem).order_by(MenuItem.position))).all()]


@router.post("/menu", response_model=MenuItemAdmin, status_code=201)
async def add_item(tenant: str, body: MenuItemIn, session: AsyncSession = Depends(admin_db)):
    cat = await _category(session, tenant, body.category)
    base = slugify(body.name)
    taken = set((await session.scalars(select(MenuItem.id).where(MenuItem.id.like(f"{base}%")))).all())
    item_id, n = base, 2
    while item_id in taken:
        item_id, n = f"{base}-{n}", n + 1
    pos = (await session.scalar(select(func.coalesce(func.max(MenuItem.position), 0)))) + 1
    item = MenuItem(
        tenant_id=tenant, id=item_id, name=body.name.strip(), price_cents=body.price,
        category=body.category, station=body.station or cat.station, vat_percent=body.vat, position=pos, active=body.active,
    )
    session.add(item)
    out = _item(item)
    await session.commit()
    return out


@router.patch("/menu/{item_id}", response_model=MenuItemAdmin)
async def edit_item(tenant: str, item_id: str, body: MenuItemPatch, session: AsyncSession = Depends(admin_db)):
    item = await session.get(MenuItem, (tenant, item_id))
    if item is None:
        raise HTTPException(404, "Artículo no encontrado")
    if body.name is not None:
        item.name = body.name.strip()
    if body.price is not None:
        item.price_cents = body.price
    if body.category is not None:
        await _category(session, tenant, body.category)
        item.category = body.category
    if body.station is not None:
        item.station = body.station
    if body.vat is not None:
        item.vat_percent = body.vat
    if body.active is not None:
        item.active = body.active
    out = _item(item)
    await session.commit()
    return out


@router.delete("/menu/{item_id}", status_code=204)
async def delete_item(tenant: str, item_id: str, session: AsyncSession = Depends(admin_db)):
    # Los pedidos antiguos guardan copia de nombre y precio, así que borrar un artículo no los altera.
    res = await session.execute(delete(MenuItem).where(MenuItem.id == item_id))
    if res.rowcount == 0:
        raise HTTPException(404, "Artículo no encontrado")
    await session.commit()


# --- mesas ---
@router.get("/tables", response_model=list[TableAdmin])
async def list_tables(tenant: str, session: AsyncSession = Depends(admin_db)):
    rows = (await session.scalars(select(DiningTable).order_by(DiningTable.position))).all()
    return [TableAdmin(id=t.id, name=t.name) for t in rows]


@router.post("/tables", response_model=TableAdmin, status_code=201)
async def add_table(tenant: str, body: TableIn, session: AsyncSession = Depends(admin_db)):
    pos = (await session.scalar(select(func.coalesce(func.max(DiningTable.position), 0)))) + 1
    table = DiningTable(tenant_id=tenant, name=body.name.strip(), position=pos)
    session.add(table)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Ya existe una mesa con ese nombre")
    out = TableAdmin(id=table.id, name=table.name)
    await session.commit()
    return out


@router.delete("/tables/{table_id}", status_code=204)
async def delete_table(tenant: str, table_id: int, session: AsyncSession = Depends(admin_db)):
    res = await session.execute(delete(DiningTable).where(DiningTable.id == table_id))
    if res.rowcount == 0:
        raise HTTPException(404, "Mesa no encontrada")
    await session.commit()


# --- ajustes del negocio ---
@router.patch("/settings", response_model=TenantOut)
async def rename_business(tenant: str, body: SettingsIn, session: AsyncSession = Depends(admin_db)):
    await session.execute(update(Tenant).where(Tenant.id == tenant).values(name=body.name.strip()))
    await session.commit()
    return TenantOut(id=tenant, name=body.name.strip())


# --- equipo ---
def _can_manage(actor_role: str, target_role: str) -> bool:
    """El propietario gestiona a todos menos a sí mismo; un administrador solo al personal de sala, cocina y caja."""
    if target_role == "owner":
        return False
    return actor_role == "owner" or target_role != "admin"


@router.get("/staff", response_model=list[StaffOut])
async def list_staff(tenant: str, session: AsyncSession = Depends(admin_db)):
    rows = (
        await session.execute(
            select(User.id, User.name, User.email, Membership.role)
            .join(Membership, Membership.user_id == User.id)
            .where(Membership.tenant_id == tenant)
            .order_by(Membership.role, User.name)
        )
    ).all()
    return [StaffOut(id=i, name=n, email=e, role=r) for i, n, e, r in rows]


@router.post("/staff", response_model=StaffOut, status_code=201)
async def add_staff(tenant: str, body: StaffIn, session: AsyncSession = Depends(admin_db)):
    if not _can_manage(session.info["role"], body.role):
        raise HTTPException(403, "Solo el propietario puede crear administradores")
    user = User(email=body.email.strip(), name=body.name.strip(), password_hash=await hash_password(body.password))
    session.add(user)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Ya existe una cuenta con ese correo")
    session.add(Membership(user_id=user.id, tenant_id=tenant, role=body.role))
    out = StaffOut(id=user.id, name=user.name, email=user.email, role=body.role)
    await session.commit()
    return out


async def _target_role(session: AsyncSession, tenant: str, user_id: int) -> str:
    role = await session.scalar(
        select(Membership.role).where(Membership.user_id == user_id, Membership.tenant_id == tenant)
    )
    if role is None:
        raise HTTPException(404, "Esa persona no pertenece a este negocio")
    return role


@router.patch("/staff/{user_id}", response_model=StaffOut)
async def change_role(tenant: str, user_id: int, body: dict, session: AsyncSession = Depends(admin_db)):
    new_role = body.get("role")
    if new_role not in ("admin", "waiter", "kitchen", "cashier"):
        raise HTTPException(422, "Rol no válido")
    current = await _target_role(session, tenant, user_id)
    if not (_can_manage(session.info["role"], current) and _can_manage(session.info["role"], new_role)):
        raise HTTPException(403, "No puedes cambiar ese rol")
    await session.execute(
        update(Membership).where(Membership.user_id == user_id, Membership.tenant_id == tenant).values(role=new_role)
    )
    user = await session.get(User, user_id)
    out = StaffOut(id=user.id, name=user.name, email=user.email, role=new_role)  # type: ignore[union-attr]
    await session.commit()
    return out


@router.delete("/staff/{user_id}", status_code=204)
async def remove_staff(tenant: str, user_id: int, session: AsyncSession = Depends(admin_db)):
    current = await _target_role(session, tenant, user_id)
    if not _can_manage(session.info["role"], current):
        raise HTTPException(403, "No puedes eliminar a esa persona")
    # Se cierra su fichaje abierto; el historial se conserva con su nombre.
    await session.execute(
        update(Shift).where(Shift.user_id == user_id, Shift.ended_at.is_(None)).values(ended_at=func.now())
    )
    await session.execute(
        delete(Membership).where(Membership.user_id == user_id, Membership.tenant_id == tenant)
    )
    # La cuenta se borra si no queda vinculada a ningún negocio.
    left = await session.scalar(select(func.count()).select_from(Membership).where(Membership.user_id == user_id))
    if not left:
        await session.execute(delete(User).where(User.id == user_id))
    await session.commit()
