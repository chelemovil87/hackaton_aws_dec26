"""Cuentas de ejemplo para los negocios sembrados (solo con DEMO_USERS=1). Contraseña de todas: demo1234.

Cada negocio tiene propietario, caja, 2 cocineros (cocina y barra) y 4 camareros, con correo personal
del tipo lucia@la-esquina.demo. `rendimiento` solo lo usa el generador de ventas (app.demo_data).
"""
from sqlalchemy import select

from .db import SessionLocal
from .models import Membership, Tenant, User
from .security import hash_password

PASSWORD = "demo1234"

# negocio -> [(rol, parte del correo antes de la @, nombre)]
STAFF: dict[str, list[tuple[str, str, str]]] = {
    "la-esquina": [
        ("owner", "dueno", "Carmen Ortega"),
        ("cashier", "caja", "Pilar Vidal"),
        ("kitchen", "sergio", "Sergio Gil"),
        ("kitchen", "ana", "Ana Beltrán"),
        ("waiter", "lucia", "Lucía Martín"),
        ("waiter", "marcos", "Marcos Ruiz"),
        ("waiter", "paula", "Paula Navarro"),
        ("waiter", "javier", "Javier Romero"),
    ],
    "burger-norte": [
        ("owner", "dueno", "Raúl Herrera"),
        ("cashier", "caja", "Irene Campos"),
        ("kitchen", "david", "David Soler"),
        ("kitchen", "laura", "Laura Pastor"),
        ("waiter", "carlos", "Carlos Méndez"),
        ("waiter", "elena", "Elena Ríos"),
        ("waiter", "pablo", "Pablo Cano"),
        ("waiter", "sofia", "Sofía Marín"),
    ],
}


def email_of(tenant: str, prefix: str) -> str:
    return f"{prefix}@{tenant}.demo"


async def seed_demo_users() -> None:
    async with SessionLocal() as session:
        tenants = set((await session.scalars(select(Tenant.id))).all())
        pw = await hash_password(PASSWORD)
        for tenant, people in STAFF.items():
            if tenant not in tenants:
                continue
            for role, prefix, name in people:
                email = email_of(tenant, prefix)
                if await session.scalar(select(User.id).where(User.email == email)) is not None:
                    continue
                user = User(email=email, name=name, password_hash=pw)
                session.add(user)
                await session.flush()
                session.add(Membership(user_id=user.id, tenant_id=tenant, role=role))
        await session.commit()
