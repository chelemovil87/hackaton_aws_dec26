"""Prepara la base de datos de un RDS vacío (idempotente). Es lo que ejecuta el despliegue en AWS una vez, como tarea de ECS.

    python -m app.db_init [--demo-data]

1. Si no existen las tablas, aplica db/init/01_schema.sql y 02_seed.sql (esquema, RLS, permisos, negocios de ejemplo).
2. Fija la clave del rol `cloudpos_app` (el que usa la API; no es propietario, así que RLS siempre le afecta).
3. Con --demo-data genera 90 días de ventas en los dos negocios de ejemplo, si todavía no los tienen.

Variables: DB_HOST, DB_PORT, DB_NAME, DB_ADMIN_USER, DB_ADMIN_PASSWORD (administrador de RDS, solo para esta tarea),
DB_USER y DB_PASSWORD (rol de la aplicación). DB_SSL=disable solo para probar contra un PostgreSQL local sin TLS (RDS exige TLS).
"""
import asyncio
import os
import sys
from pathlib import Path

import asyncpg

SQL_DIR = Path(__file__).resolve().parent.parent / "db" / "init"


def _literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


async def main(demo: bool) -> None:
    conn = await asyncpg.connect(
        host=os.environ["DB_HOST"], port=int(os.getenv("DB_PORT", "5432")), database=os.getenv("DB_NAME", "cloudpos"),
        user=os.environ["DB_ADMIN_USER"], password=os.environ["DB_ADMIN_PASSWORD"], ssl=os.getenv("DB_SSL", "require"),
    )
    try:
        if await conn.fetchval("SELECT to_regclass('public.tenants')") is None:
            for name in ("01_schema.sql", "02_seed.sql"):
                print(f"Aplicando {name}…", flush=True)
                await conn.execute((SQL_DIR / name).read_text(encoding="utf-8"))
        else:
            print("El esquema ya existe: no se toca.", flush=True)
        app_user = os.getenv("DB_USER", "cloudpos_app")
        await conn.execute(f'ALTER ROLE "{app_user}" PASSWORD {_literal(os.environ["DB_PASSWORD"])}')
        print(f"Clave del rol {app_user} actualizada.", flush=True)
    finally:
        await conn.close()

    if demo:
        # Se importa aquí: así la API de la tarea usa ya la clave nueva del rol de la aplicación.
        from .demo_data import generate
        from .demo import STAFF

        for tenant in STAFF:
            try:
                await generate(tenant, 90, force=False)
            except SystemExit as e:  # ya tiene datos (o no existe el negocio): no es un error
                print(f"{tenant}: {e}", flush=True)


if __name__ == "__main__":
    asyncio.run(main("--demo-data" in sys.argv))
