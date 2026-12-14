from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .db import engine
from .realtime import hub
from .demo import seed_demo_users
from .routers import admin, auth, orders, public, reports, team, ws
from .static_site import mount_frontend


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.demo_users:
        await seed_demo_users()
    await hub.start(settings.redis_url)
    yield
    await hub.stop()
    await engine.dispose()


app = FastAPI(title="CloudPOS API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(public.router)
app.include_router(auth.router)
app.include_router(orders.router)
app.include_router(admin.router)
app.include_router(reports.router)
app.include_router(team.router)
app.include_router(ws.router)

# Con STATIC_DIR, la API sirve también el frontend (despliegue en un único contenedor). Va al final: las rutas de la API tienen prioridad.
if settings.static_dir:
    mount_frontend(app, settings.static_dir)
