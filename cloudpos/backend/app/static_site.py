"""Sirve el frontend compilado desde la propia API (un solo contenedor: lo que necesita AWS Lightsail Containers).

Se activa con STATIC_DIR=/ruta/al/dist. Los archivos con extensión (assets, iconos, manifest) se sirven tal cual y las
rutas del front (react-router) devuelven index.html. /api y /ws nunca se tocan: un 404 de la API sigue siendo un 404 JSON.
"""
import mimetypes
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response

NO_CACHE = {"Cache-Control": "no-cache"}
IMMUTABLE = {"Cache-Control": "public, max-age=31536000, immutable"}


def mount_frontend(app: FastAPI, static_dir: str) -> bool:
    root = Path(static_dir).resolve()
    index = root / "index.html"
    if not index.is_file():
        return False

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str) -> Response:
        if path.startswith(("api/", "ws/")) or path in ("api", "ws"):
            raise HTTPException(404, "No encontrado")
        target = (root / path).resolve()
        if path and target.is_file() and root in target.parents:  # nunca fuera de la carpeta del front
            headers = IMMUTABLE if path.startswith("assets/") else NO_CACHE
            media = mimetypes.guess_type(target.name)[0]
            return FileResponse(target, headers=headers, media_type=media)
        return FileResponse(index, headers=NO_CACHE)

    return True
