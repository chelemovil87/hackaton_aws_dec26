import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..db import TenantNotFound, tenant_scope
from ..deps import role_in
from ..realtime import hub
from ..security import InvalidToken, decode_token
from ..services import shift_orders, to_out

router = APIRouter()


@router.websocket("/ws/t/{tenant}")
async def tenant_socket(websocket: WebSocket, tenant: str):
    """Canal en tiempo real de un negocio.

    1. El cliente envía como primer mensaje `{"type":"auth","token":"<JWT>"}` (el token no va en la URL
       para que no quede en los registros de acceso). Sin él en 10 s, o si no pertenece al negocio, se cierra
       (4401 sin sesión válida, 4403 sin permiso).
    2. El servidor responde `snapshot` con los pedidos del turno; después llegan `order.created` y `order.updated`.
    3. El cliente puede enviar el texto `ping` cada ~25 s y recibe `pong`.
    """
    await websocket.accept()
    try:
        first = await asyncio.wait_for(websocket.receive_json(), timeout=10)
        user_id = decode_token(str(first.get("token", "")))
    except (asyncio.TimeoutError, InvalidToken, ValueError, AttributeError):
        await websocket.close(code=4401, reason="Sesión no válida")
        return
    except WebSocketDisconnect:
        return
    if await role_in(user_id, tenant) is None:
        await websocket.close(code=4403, reason="Sin acceso a este negocio")
        return

    hub.join(tenant, websocket)  # primero suscribirse y luego leer: así no se pierde ningún evento
    try:
        try:
            async with tenant_scope(tenant) as session:
                orders = [to_out(o).model_dump(mode="json") for o in await shift_orders(session)]
        except TenantNotFound:
            await websocket.close(code=4404, reason="Negocio no encontrado")
            return
        await websocket.send_json({"type": "snapshot", "orders": orders})
        while True:
            if await websocket.receive_text() == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        hub.leave(tenant, websocket)
