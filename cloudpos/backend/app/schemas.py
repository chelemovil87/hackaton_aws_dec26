"""Contratos de la API.

Los nombres (camelCase), los precios en céntimos y las marcas de tiempo en milisegundos
coinciden con los tipos del frontend (src/lib/types.ts) para poder cambiar su store sin tocar pantallas.
"""
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["received", "preparing", "ready", "delivered"]
Station = Literal["kitchen", "bar"]
Vat = Literal[0, 4, 10, 21]  # tipos de IVA en España
PaymentMethod = Literal["cash", "card"]
Role = Literal["owner", "admin", "waiter", "kitchen", "cashier"]
EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class MenuItemOut(BaseModel):
    id: str
    name: str
    price: int
    category: str
    station: Station


class CategoryOut(BaseModel):
    id: str
    name: str
    station: Station


class TenantConfig(BaseModel):
    id: str
    name: str
    tables: list[str]
    categories: list[CategoryOut]
    menu: list[MenuItemOut]


class TenantOut(BaseModel):
    id: str
    name: str


class LineIn(BaseModel):
    itemId: str
    qty: int = Field(ge=1, le=99)


class OrderIn(BaseModel):
    table: str
    lines: list[LineIn] = Field(min_length=1, max_length=50)
    note: str | None = Field(default=None, max_length=200)


class LineOut(BaseModel):
    itemId: str
    name: str
    price: int
    qty: int


class OrderOut(BaseModel):
    id: str
    number: int
    tenantId: str
    accountId: int
    station: Station
    table: str
    lines: list[LineOut]
    note: str | None = None
    status: Status
    createdAt: int
    updatedAt: int
    paidAt: int | None = None
    paymentMethod: PaymentMethod | None = None


class StatusIn(BaseModel):
    status: Literal["preparing", "ready", "delivered"]


class PayIn(BaseModel):
    method: PaymentMethod


class ShiftSummary(BaseModel):
    paidCount: int
    collected: int
    cash: int
    card: int
    average: int
    pending: int


# --- acceso ---
class RegisterIn(BaseModel):
    businessName: str = Field(min_length=2, max_length=60)
    name: str = Field(min_length=1, max_length=60)
    email: str = Field(pattern=EMAIL, max_length=120)
    password: str = Field(min_length=8, max_length=100)


class LoginIn(BaseModel):
    email: str = Field(max_length=120)
    password: str = Field(max_length=100)


class UserOut(BaseModel):
    id: int
    name: str
    email: str


class MembershipOut(BaseModel):
    tenantId: str
    tenantName: str
    role: Role


class MeOut(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]


class AuthOut(MeOut):
    token: str


# --- administración ---
class MenuItemAdmin(MenuItemOut):
    vat: Vat
    active: bool


class CategoryAdmin(CategoryOut):
    items: int


class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    station: Station = "kitchen"


class CategoryPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=40)
    station: Station | None = None


class CategoryOrder(BaseModel):
    ids: list[str]


class MenuItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    price: int = Field(ge=0, le=1_000_000)
    category: str = Field(min_length=1, max_length=60)
    station: Station | None = None   # si no se indica: barra para bebidas, cocina para el resto
    vat: Vat = 10
    active: bool = True


class MenuItemPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    price: int | None = Field(default=None, ge=0, le=1_000_000)
    category: str | None = Field(default=None, min_length=1, max_length=60)
    station: Station | None = None
    vat: Vat | None = None
    active: bool | None = None


class TableAdmin(BaseModel):
    id: int
    name: str


class TableIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class SettingsIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)


class StaffOut(BaseModel):
    id: int
    name: str
    email: str
    role: Role


class StaffIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    email: str = Field(pattern=EMAIL, max_length=120)
    password: str = Field(min_length=8, max_length=100)
    role: Literal["admin", "waiter", "kitchen", "cashier"]


# --- registro de empleados ---
Area = Literal["floor", "kitchen", "bar", "cashier", "break"]


class PresenceIn(BaseModel):
    area: Literal["floor", "kitchen", "bar", "cashier", "break", "out"]


class PresenceOut(BaseModel):
    userId: int
    name: str
    role: Role
    area: Area | None = None      # None = fuera
    since: int | None = None      # ms desde que está en esa zona


class ShiftOut(BaseModel):
    id: int
    userId: int | None
    name: str
    area: Area
    startedAt: int
    endedAt: int | None = None
