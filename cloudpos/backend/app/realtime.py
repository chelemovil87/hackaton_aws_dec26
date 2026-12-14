"""Distribución de eventos en tiempo real.

Cada cambio se publica en Redis (canal por inquilino) y cada instancia de la API reenvía el mensaje a los
WebSockets conectados a ese inquilino. Así, con varias instancias detrás de un balanceador, una comanda
creada en una instancia llega a la pantalla de cocina conectada a otra.
"""
import asyncio
import json
import logging
from collections import defaultdict

from fastapi import WebSocket
from redis.asyncio import Redis

log = logging.getLogger("cloudpos.realtime")
PREFIX = "cloudpos:tenant:"


class Hub:
    def __init__(self) -> None:
        self.rooms: dict[str, set[WebSocket]] = defaultdict(set)
        self.redis: Redis | None = None
        self._pubsub = None
        self._task: asyncio.Task | None = None

    @property
    def mode(self) -> str:
        return "redis" if self.redis else "memory"

    async def start(self, redis_url: str) -> None:
        if not redis_url:
            return
        self.redis = Redis.from_url(redis_url, decode_responses=True)
        self._pubsub = self.redis.pubsub()
        await self._pubsub.psubscribe(f"{PREFIX}*")
        self._task = asyncio.create_task(self._listen())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
        if self._pubsub:
            await self._pubsub.aclose()
        if self.redis:
            await self.redis.aclose()

    def join(self, tenant: str, ws: WebSocket) -> None:
        self.rooms[tenant].add(ws)

    def leave(self, tenant: str, ws: WebSocket) -> None:
        self.rooms[tenant].discard(ws)

    async def publish(self, tenant: str, event: dict) -> None:
        payload = json.dumps(event)
        if self.redis:
            await self.redis.publish(f"{PREFIX}{tenant}", payload)
        else:
            await self._fanout(tenant, payload)

    async def _listen(self) -> None:
        assert self._pubsub is not None
        async for msg in self._pubsub.listen():
            if msg["type"] != "pmessage":
                continue
            tenant = msg["channel"].removeprefix(PREFIX)
            await self._fanout(tenant, msg["data"])

    async def _fanout(self, tenant: str, payload: str) -> None:
        for ws in list(self.rooms.get(tenant, ())):
            try:
                await ws.send_text(payload)
            except Exception:  # conexión caída: se limpia al desconectar
                log.debug("no se pudo enviar a un cliente", exc_info=True)
                self.rooms[tenant].discard(ws)


hub = Hub()
