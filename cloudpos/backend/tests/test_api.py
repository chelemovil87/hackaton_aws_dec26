"""Pruebas de integración: necesitan PostgreSQL con el esquema de db/init y DEMO_USERS=1."""
import asyncio
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.demo import STAFF
from app.main import app
from app.security import login_limiter


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# Alias de los tests -> primera persona de ese rol en cada negocio (app/demo.py)
FIRST = {t: {r: p for r, p, _ in reversed(people)} for t, people in STAFF.items()}
ALIAS = {"camarero": "waiter", "cocina": "kitchen"}


def login(client, tenant, who):
    who = FIRST[tenant][ALIAS[who]] if who in ALIAS else who
    r = client.post("/api/auth/login", json={"email": f"{who}@{tenant}.demo", "password": "demo1234"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def sample_item(tenant):
    return "croquetas" if tenant == "la-esquina" else "doble"


def order(client, h, tenant="la-esquina", table="Mesa 1", lines=None, note=None):
    if lines is None:
        lines = [{"itemId": sample_item(tenant), "qty": 2}]
    return client.post(f"/api/t/{tenant}/orders", json={"table": table, "lines": lines, "note": note}, headers=h)


# ---------- acceso ----------
def test_sin_sesion_no_se_entra(client):
    assert client.get("/api/t/la-esquina/config").status_code == 401
    assert client.get("/api/t/la-esquina/orders", headers={"Authorization": "Bearer basura"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401


def test_registro_crea_negocio_y_propietario(client):
    mail = f"nuevo-{uuid.uuid4().hex[:6]}@ejemplo.com"
    r = client.post("/api/auth/register", json={"businessName": "Café Ñandú", "name": "Ana", "email": mail, "password": "secreto123"})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["memberships"][0]["role"] == "owner" and data["memberships"][0]["tenantId"].startswith("cafe-nandu")
    h = {"Authorization": f"Bearer {data['token']}"}
    t = data["memberships"][0]["tenantId"]
    cfg = client.get(f"/api/t/{t}/config", headers=h).json()
    assert cfg["tables"] and cfg["menu"]  # arranca con mesas y carta de ejemplo
    # correo repetido (sin distinguir mayúsculas) y contraseña corta
    assert client.post("/api/auth/register", json={"businessName": "Otro", "name": "B", "email": mail.upper(), "password": "secreto123"}).status_code == 409
    assert client.post("/api/auth/register", json={"businessName": "Otro", "name": "B", "email": "x@y.es", "password": "corta"}).status_code == 422


def test_login_correcto_incorrecto_y_limite_de_intentos(client):
    ok = client.post("/api/auth/login", json={"email": "DUENO@la-esquina.demo", "password": "demo1234"})
    assert ok.status_code == 200 and ok.json()["memberships"][0]["role"] == "owner"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {ok.json()['token']}"}).json()["user"]["email"] == "dueno@la-esquina.demo"
    login_limiter.hits.clear()
    bad = {"email": "caja@la-esquina.demo", "password": "mal"}
    assert [client.post("/api/auth/login", json=bad).status_code for _ in range(8)] == [401] * 8
    assert client.post("/api/auth/login", json=bad).status_code == 429
    assert client.post("/api/auth/login", json={"email": "caja@la-esquina.demo", "password": "demo1234"}).status_code == 429  # bloqueado también con la buena
    login_limiter.hits.clear()
    assert client.post("/api/auth/login", json={"email": "nadie@nada.es", "password": "demo1234"}).status_code == 401


# ---------- aislamiento entre negocios ----------
def test_un_usuario_no_entra_en_otro_negocio(client):
    owner_a = login(client, "la-esquina", "dueno")
    for path in ("config", "orders", "summary", "admin/menu", "admin/staff"):
        assert client.get(f"/api/t/burger-norte/{path}", headers=owner_a).status_code == 403, path
    assert order(client, owner_a, tenant="burger-norte").status_code == 403
    # un negocio que no existe responde igual que uno ajeno: no se puede averiguar qué negocios hay
    assert client.get("/api/t/no-existe/config", headers=owner_a).status_code == 403


def test_pedidos_de_un_negocio_no_aparecen_en_otro(client):
    a, b = login(client, "la-esquina", "camarero"), login(client, "burger-norte", "camarero")
    o = order(client, a).json()[0]
    ids = {x["id"] for x in client.get("/api/t/burger-norte/orders", headers=b).json()}
    assert o["id"] not in ids and all(i.startswith("burger-norte-") for i in ids)
    # una cuenta de otro negocio ni siquiera existe para este: no se puede cobrar
    assert client.post(f"/api/t/burger-norte/accounts/{o['accountId']}/pay", json={"method": "cash"}, headers=login(client, "burger-norte", "caja")).status_code == 404
    assert client.get(f"/api/t/la-esquina/orders", headers=a).status_code == 200


# ---------- roles ----------
def test_cada_rol_solo_puede_lo_suyo(client):
    waiter, kitchen, cashier, owner = (login(client, "la-esquina", w) for w in ("camarero", "cocina", "caja", "dueno"))
    assert order(client, kitchen).status_code == 403            # cocina no toma pedidos
    first = order(client, waiter, table="Mesa 2").json()[0]
    n, acc = first["number"], first["accountId"]
    base = f"/api/t/la-esquina/orders/{n}"
    assert client.post(f"{base}/status", json={"status": "preparing"}, headers=waiter).status_code == 403  # sala no cocina
    assert client.post(f"{base}/status", json={"status": "preparing"}, headers=kitchen).status_code == 200
    assert client.post(f"{base}/status", json={"status": "ready"}, headers=kitchen).status_code == 200
    assert client.post(f"{base}/status", json={"status": "delivered"}, headers=kitchen).status_code == 403  # cocina no entrega
    assert client.post(f"{base}/status", json={"status": "delivered"}, headers=waiter).status_code == 200
    pay = f"/api/t/la-esquina/accounts/{acc}/pay"
    assert client.post(pay, json={"method": "card"}, headers=waiter).status_code == 403       # camarero no cobra
    assert client.get("/api/t/la-esquina/summary", headers=waiter).status_code == 403
    assert client.post(pay, json={"method": "card"}, headers=cashier).status_code == 200
    assert client.post(pay, json={"method": "card"}, headers=owner).status_code == 409
    # solo propietario y administradores usan el panel de administración
    for h in (waiter, kitchen, cashier):
        assert client.get("/api/t/la-esquina/admin/menu", headers=h).status_code == 403
        assert client.post("/api/t/la-esquina/admin/tables", json={"name": "Hack"}, headers=h).status_code == 403
    assert client.get("/api/t/la-esquina/admin/menu", headers=owner).status_code == 200


def test_flujo_de_estados_y_resumen(client):
    waiter, kitchen, cashier = (login(client, "la-esquina", w) for w in ("camarero", "cocina", "caja"))
    before = client.get("/api/t/la-esquina/summary", headers=cashier).json()
    o = order(client, waiter, table="Mesa 3").json()[0]
    base = f"/api/t/la-esquina/orders/{o['number']}"
    assert client.post(f"{base}/status", json={"status": "ready"}, headers=kitchen).status_code == 409  # no se salta pasos
    for st, h in (("preparing", kitchen), ("ready", kitchen), ("delivered", waiter)):
        assert client.post(f"{base}/status", json={"status": st}, headers=h).json()["status"] == st
    # entregar NO cierra la cuenta: sigue abierta (sin cobro) hasta que caja cobra
    summ = client.get("/api/t/la-esquina/summary", headers=cashier).json()
    assert summ["paidCount"] == before["paidCount"] and summ["pending"] - before["pending"] == 1900
    paid = client.post(f"/api/t/la-esquina/accounts/{o['accountId']}/pay", json={"method": "card"}, headers=cashier).json()
    assert paid[0]["paymentMethod"] == "card" and paid[0]["paidAt"]
    after = client.get("/api/t/la-esquina/summary", headers=cashier).json()
    assert after["card"] - before["card"] == 1900 and after["paidCount"] == before["paidCount"] + 1
    assert after["pending"] == before["pending"]


def test_ronda_se_divide_en_cocina_y_barra(client):
    waiter, kitchen = login(client, "la-esquina", "camarero"), login(client, "la-esquina", "cocina")
    r = order(client, waiter, table="Mesa 4", lines=[{"itemId": "croquetas", "qty": 1}, {"itemId": "cana", "qty": 2}, {"itemId": "bravas", "qty": 1}], note="sin hielo")
    assert r.status_code == 201
    tickets = {t["station"]: t for t in r.json()}
    assert set(tickets) == {"kitchen", "bar"} and tickets["kitchen"]["number"] != tickets["bar"]["number"]
    assert {l["itemId"] for l in tickets["kitchen"]["lines"]} == {"croquetas", "bravas"}
    assert [l["itemId"] for l in tickets["bar"]["lines"]] == ["cana"]
    assert tickets["kitchen"]["accountId"] == tickets["bar"]["accountId"]       # misma cuenta
    assert tickets["bar"]["note"] == "sin hielo"
    # una ronda solo de bebidas genera un único ticket de barra
    only_bar = order(client, waiter, table="Mesa 4", lines=[{"itemId": "agua", "qty": 1}]).json()
    assert [t["station"] for t in only_bar] == ["bar"]


def test_la_cuenta_sigue_abierta_entre_rondas_hasta_cobrar(client):
    waiter, kitchen, cashier = (login(client, "la-esquina", w) for w in ("camarero", "cocina", "caja"))
    before = client.get("/api/t/la-esquina/summary", headers=cashier).json()
    r1 = order(client, waiter, table="Mesa 5", lines=[{"itemId": "cana", "qty": 2}]).json()      # 5,00 €
    acc = r1[0]["accountId"]
    # la bebida se sirve y la mesa sigue sin pagar
    for st, h in (("preparing", kitchen), ("ready", kitchen), ("delivered", waiter)):
        assert client.post(f"/api/t/la-esquina/orders/{r1[0]['number']}/status", json={"status": st}, headers=h).status_code == 200
    # más tarde piden comida y otra bebida: misma cuenta
    r2 = order(client, waiter, table="Mesa 5", lines=[{"itemId": "tortilla", "qty": 1}, {"itemId": "vino", "qty": 1}]).json()
    assert {t["accountId"] for t in r2} == {acc}
    mid = client.get("/api/t/la-esquina/summary", headers=cashier).json()
    assert mid["paidCount"] == before["paidCount"] and mid["pending"] - before["pending"] == 500 + 900 + 320
    # el cobro cierra toda la cuenta de una vez y no cuenta como varios pedidos
    paid = client.post(f"/api/t/la-esquina/accounts/{acc}/pay", json={"method": "cash"}, headers=cashier)
    assert paid.status_code == 200 and len(paid.json()) == 3 and all(t["paidAt"] for t in paid.json())
    end = client.get("/api/t/la-esquina/summary", headers=cashier).json()
    assert end["paidCount"] == before["paidCount"] + 1 and end["cash"] - before["cash"] == 500 + 900 + 320
    # tras cobrar, la mesa queda libre: el siguiente pedido abre una cuenta NUEVA
    r3 = order(client, waiter, table="Mesa 5", lines=[{"itemId": "agua", "qty": 1}]).json()
    assert r3[0]["accountId"] != acc
    assert client.post(f"/api/t/la-esquina/accounts/{acc}/pay", json={"method": "cash"}, headers=cashier).status_code == 409


def test_barra_y_cocina_se_pueden_cambiar_en_la_carta(client):
    owner = login(client, "burger-norte", "dueno")
    base = "/api/t/burger-norte/admin/menu"
    cola = next(i for i in client.get(base, headers=owner).json() if i["id"] == "cola")
    assert cola["station"] == "bar"                                                # bebidas → barra por defecto
    it = client.post(base, json={"name": "Granizado", "price": 300, "category": "bebidas", "station": "kitchen"}, headers=owner).json()
    assert it["station"] == "kitchen"                                              # se puede forzar otra estación
    assert client.patch(f"{base}/{it['id']}", json={"station": "bar"}, headers=owner).json()["station"] == "bar"
    assert client.post(base, json={"name": "Flan de la casa", "price": 300, "category": "postres"}, headers=owner).json()["station"] == "kitchen"


# ---------- administración ----------
def test_admin_carta_mesas_y_ajustes(client):
    owner = login(client, "burger-norte", "dueno")
    waiter = login(client, "burger-norte", "camarero")
    base = "/api/t/burger-norte"
    # alta, edición y retirada de la carta
    it = client.post(f"{base}/admin/menu", json={"name": "Wrap vegano", "price": 990, "category": "principales"}, headers=owner)
    assert it.status_code == 201 and it.json()["id"] == "wrap-vegano"
    assert client.post(f"{base}/admin/menu", json={"name": "Wrap vegano", "price": 1, "category": "principales"}, headers=owner).json()["id"] == "wrap-vegano-2"
    assert "wrap-vegano" in {i["id"] for i in client.get(f"{base}/config", headers=waiter).json()["menu"]}
    assert client.patch(f"{base}/admin/menu/wrap-vegano", json={"price": 1090}, headers=owner).json()["price"] == 1090
    assert order(client, waiter, tenant="burger-norte", lines=[{"itemId": "wrap-vegano", "qty": 1}]).json()[0]["lines"][0]["price"] == 1090
    client.patch(f"{base}/admin/menu/wrap-vegano", json={"active": False}, headers=owner)  # agotado
    assert "wrap-vegano" not in {i["id"] for i in client.get(f"{base}/config", headers=waiter).json()["menu"]}
    assert order(client, waiter, tenant="burger-norte", lines=[{"itemId": "wrap-vegano", "qty": 1}]).status_code == 422
    assert client.delete(f"{base}/admin/menu/wrap-vegano", headers=owner).status_code == 204
    assert client.delete(f"{base}/admin/menu/wrap-vegano-2", headers=owner).status_code == 204
    assert client.delete(f"{base}/admin/menu/wrap-vegano", headers=owner).status_code == 404
    # no se puede tocar la carta de otro negocio aunque se conozca el id del artículo
    assert client.patch("/api/t/la-esquina/admin/menu/cana", json={"price": 1}, headers=owner).status_code == 403
    # mesas
    t = client.post(f"{base}/admin/tables", json={"name": "Barra"}, headers=owner).json()
    assert client.post(f"{base}/admin/tables", json={"name": "Barra"}, headers=owner).status_code == 409
    assert "Barra" in client.get(f"{base}/config", headers=waiter).json()["tables"]
    assert client.delete(f"{base}/admin/tables/{t['id']}", headers=owner).status_code == 204
    # ajustes
    assert client.patch(f"{base}/admin/settings", json={"name": "Burger Norte 2"}, headers=owner).json()["name"] == "Burger Norte 2"
    client.patch(f"{base}/admin/settings", json={"name": "Burger Norte"}, headers=owner)


def test_admin_equipo_y_jerarquia(client):
    owner = login(client, "burger-norte", "dueno")
    base = "/api/t/burger-norte/admin/staff"
    mail = lambda p: f"{p}-{uuid.uuid4().hex[:6]}@burger.test"
    adm = client.post(base, json={"name": "Admin", "email": mail("adm"), "password": "password1", "role": "admin"}, headers=owner)
    assert adm.status_code == 201
    adm_h = {"Authorization": "Bearer " + client.post("/api/auth/login", json={"email": adm.json()["email"], "password": "password1"}).json()["token"]}
    # un administrador crea personal, pero no otros administradores ni toca al propietario
    cam = client.post(base, json={"name": "Cam", "email": mail("cam"), "password": "password1", "role": "waiter"}, headers=adm_h)
    assert cam.status_code == 201
    assert client.post(base, json={"name": "X", "email": mail("x"), "password": "password1", "role": "admin"}, headers=adm_h).status_code == 403
    owner_id = next(s["id"] for s in client.get(base, headers=adm_h).json() if s["role"] == "owner")
    assert client.delete(f"{base}/{owner_id}", headers=adm_h).status_code == 403
    assert client.delete(f"{base}/{adm.json()['id']}", headers=adm_h).status_code == 403
    # cambio de rol y baja: el empleado dado de baja ya no puede entrar
    assert client.patch(f"{base}/{cam.json()['id']}", json={"role": "cashier"}, headers=adm_h).json()["role"] == "cashier"
    assert client.get("/api/t/burger-norte/summary", headers={"Authorization": "Bearer " + client.post("/api/auth/login", json={"email": cam.json()["email"], "password": "password1"}).json()["token"]}).status_code == 200
    assert client.delete(f"{base}/{cam.json()['id']}", headers=adm_h).status_code == 204
    assert client.post("/api/auth/login", json={"email": cam.json()["email"], "password": "password1"}).status_code == 401
    assert client.delete(f"{base}/{adm.json()['id']}", headers=owner).status_code == 204
    # el equipo de un negocio no se ve desde otro
    assert client.get("/api/t/la-esquina/admin/staff", headers=owner).status_code == 403


def test_validaciones_de_pedido(client):
    h = login(client, "la-esquina", "camarero")
    assert order(client, h, table="Mesa 99").status_code == 422
    assert order(client, h, lines=[{"itemId": "menudoble", "qty": 1}]).status_code == 422
    assert order(client, h, lines=[]).status_code == 422
    assert order(client, h, lines=[{"itemId": "cana", "qty": 0}]).status_code == 422


# ---------- base de datos ----------
def test_rls_en_la_base_de_datos():
    """Aunque la API tuviera un fallo, PostgreSQL no entrega filas de otro inquilino."""

    async def run():
        engine = create_async_engine(settings.database_url)
        async with async_sessionmaker(engine)() as s:
            async with s.begin():
                assert await s.scalar(text("SELECT count(*) FROM orders")) == 0  # sin inquilino activo no se ve nada
        async with async_sessionmaker(engine)() as s:
            async with s.begin():
                await s.execute(text("SELECT set_config('app.tenant_id', 'burger-norte', true)"))
                seen = (await s.scalars(text("SELECT DISTINCT tenant_id FROM menu_items"))).all()
                assert set(seen) == {"burger-norte"}
        async with async_sessionmaker(engine)() as s:
            with pytest.raises(DBAPIError):  # WITH CHECK impide escribir en otro inquilino
                async with s.begin():
                    await s.execute(text("SELECT set_config('app.tenant_id', 'burger-norte', true)"))
                    await s.execute(text("INSERT INTO order_counters (tenant_id, last_number) VALUES ('la-esquina', 0)"))
        await engine.dispose()

    asyncio.run(run())


# ---------- WebSocket ----------
def token_of(h):
    return h["Authorization"].split()[1]


def test_websocket_exige_sesion_y_pertenencia(client):
    owner_a = login(client, "la-esquina", "dueno")
    with client.websocket_connect("/ws/t/la-esquina") as ws:
        ws.send_json({"type": "auth", "token": "basura"})
        with pytest.raises(Exception):
            ws.receive_json()
    with client.websocket_connect("/ws/t/burger-norte") as ws:  # token válido pero de otro negocio
        ws.send_json({"type": "auth", "token": token_of(owner_a)})
        with pytest.raises(Exception):
            ws.receive_json()


def test_websocket_eventos_por_negocio(client):
    wa, wb = login(client, "la-esquina", "camarero"), login(client, "burger-norte", "camarero")
    kb = login(client, "burger-norte", "cocina")
    with client.websocket_connect("/ws/t/burger-norte") as ws_b, client.websocket_connect("/ws/t/la-esquina") as ws_a:
        for ws, h in ((ws_b, wb), (ws_a, wa)):
            ws.send_json({"type": "auth", "token": token_of(h)})
            assert ws.receive_json()["type"] == "snapshot"
        mine = order(client, wa, table="Terraza 1").json()[0]
        theirs = order(client, wb, tenant="burger-norte", table="Mesa 1").json()[0]
        assert ws_a.receive_json()["order"]["id"] == mine["id"]
        ev = ws_b.receive_json()  # lo primero que ve burger-norte es SU pedido
        assert ev["type"] == "order.created" and ev["order"]["id"] == theirs["id"]
        client.post(f"/api/t/burger-norte/orders/{theirs['number']}/status", json={"status": "preparing"}, headers=kb)
        ev = ws_b.receive_json()
        assert ev["type"] == "order.updated" and ev["order"]["status"] == "preparing"
        ws_b.send_text("ping")
        assert ws_b.receive_text() == "pong"


# ---------- registro de empleados ----------
def board(client, h, tenant="la-esquina"):
    r = client.get(f"/api/t/{tenant}/presence", headers=h)
    assert r.status_code == 200, r.text
    return {p["name"]: p for p in r.json()}


def test_fichar_y_tablero_de_equipo(client):
    waiter, kitchen, owner = (login(client, "la-esquina", w) for w in ("camarero", "cocina", "dueno"))
    me = lambda h, area: client.post("/api/t/la-esquina/presence/me", json={"area": area}, headers=h)

    assert board(client, kitchen)["Lucía Martín"]["area"] is None  # nadie ha fichado: todos fuera
    r = me(waiter, "floor")
    assert r.status_code == 200
    assert next(p for p in r.json() if p["name"] == "Lucía Martín")["area"] == "floor"  # la respuesta ya refleja el cambio
    assert me(kitchen, "kitchen").status_code == 200
    b = board(client, kitchen)  # cualquier rol ve el tablero
    assert b["Lucía Martín"]["area"] == "floor" and b["Sergio Gil"]["area"] == "kitchen" and b["Lucía Martín"]["since"]

    # repetir la misma zona no crea tramos nuevos; cambiar de zona cierra el anterior y abre otro
    me(waiter, "floor")
    me(waiter, "break")
    shifts = [s for s in client.get("/api/t/la-esquina/admin/attendance", headers=owner).json() if s["name"] == "Lucía Martín"]
    assert [s["area"] for s in shifts] == ["break", "floor"]
    assert shifts[0]["endedAt"] is None and shifts[1]["endedAt"] is not None

    me(waiter, "out")
    assert board(client, owner)["Lucía Martín"]["area"] is None
    assert all(s["endedAt"] for s in client.get("/api/t/la-esquina/admin/attendance", headers=owner).json() if s["name"] == "Lucía Martín")
    assert me(waiter, "cielo").status_code == 422


def test_solo_admin_mueve_a_otros_y_ve_el_historial(client):
    waiter, cashier, owner = (login(client, "la-esquina", w) for w in ("camarero", "caja", "dueno"))
    ids = {p["name"]: p["userId"] for p in client.get("/api/t/la-esquina/presence", headers=owner).json()}
    url = f"/api/t/la-esquina/admin/presence/{ids['Pilar Vidal']}"
    assert client.post(url, json={"area": "cashier"}, headers=waiter).status_code == 403
    assert client.get("/api/t/la-esquina/admin/attendance", headers=waiter).status_code == 403
    r = client.post(url, json={"area": "cashier"}, headers=owner)
    assert r.status_code == 200 and next(p for p in r.json() if p["name"] == "Pilar Vidal")["area"] == "cashier"
    assert board(client, cashier)["Pilar Vidal"]["area"] == "cashier"
    assert client.post(url, json={"area": "out"}, headers=owner).status_code == 200
    assert client.post("/api/t/la-esquina/admin/presence/999999", json={"area": "floor"}, headers=owner).status_code == 404


def test_equipo_aislado_entre_negocios(client):
    owner_a, owner_b = login(client, "la-esquina", "dueno"), login(client, "burger-norte", "dueno")
    ids_a = {p["userId"] for p in client.get("/api/t/la-esquina/presence", headers=owner_a).json()}
    assert client.get("/api/t/la-esquina/presence", headers=owner_b).status_code == 403
    assert client.get("/api/t/la-esquina/admin/attendance", headers=owner_b).status_code == 403
    # no se puede fichar ni mover a alguien de otro negocio
    assert client.post(f"/api/t/burger-norte/admin/presence/{next(iter(ids_a))}", json={"area": "floor"}, headers=owner_b).status_code == 404
    assert not ids_a & {p["userId"] for p in client.get("/api/t/burger-norte/presence", headers=owner_b).json()}


def test_baja_cierra_el_fichaje_y_conserva_el_historial(client):
    owner = login(client, "burger-norte", "dueno")
    mail = f"temp-{uuid.uuid4().hex[:6]}@burger.test"
    s = client.post("/api/t/burger-norte/admin/staff", json={"name": "Temporal", "email": mail, "password": "password1", "role": "waiter"}, headers=owner).json()
    tok = client.post("/api/auth/login", json={"email": mail, "password": "password1"}).json()["token"]
    assert client.post("/api/t/burger-norte/presence/me", json={"area": "floor"}, headers={"Authorization": f"Bearer {tok}"}).status_code == 200
    assert client.delete(f"/api/t/burger-norte/admin/staff/{s['id']}", headers=owner).status_code == 204
    row = next(x for x in client.get("/api/t/burger-norte/admin/attendance", headers=owner).json() if x["name"] == "Temporal")
    assert row["endedAt"] is not None and row["userId"] is None  # historial intacto, cuenta desvinculada
    assert "Temporal" not in board(client, owner, "burger-norte")


def test_pedidos_simultaneos_de_una_mesa_libre_usan_una_sola_cuenta(client):
    from concurrent.futures import ThreadPoolExecutor

    h = login(client, "la-esquina", "camarero")
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda _: order(client, h, table="Terraza 2", lines=[{"itemId": "agua", "qty": 1}]), range(6)))
    ok = [r for r in res if r.status_code == 201]
    assert ok and all(r.status_code in (201, 409) for r in res)
    assert len({t["accountId"] for r in ok for t in r.json()}) == 1


# ---------- informes ----------
def _today():
    from datetime import date

    return date.today().isoformat()


def report(client, h, tenant="la-esquina", **kw):
    q = {"from": _today(), "to": _today(), "tz": "UTC", **kw}
    return client.get(f"/api/t/{tenant}/reports", params=q, headers=h)


def test_informes_solo_para_propietario_y_administradores(client):
    for who in ("camarero", "cocina", "caja"):
        h = login(client, "la-esquina", who)
        assert report(client, h).status_code == 403
        assert client.get("/api/t/la-esquina/reports/sales.csv", params={"from": _today(), "to": _today()}, headers=h).status_code == 403
    assert client.get("/api/t/la-esquina/reports", params={"from": _today(), "to": _today()}).status_code == 401
    owner = login(client, "la-esquina", "dueno")
    assert report(client, owner).status_code == 200
    assert report(client, login(client, "burger-norte", "dueno"), tenant="la-esquina").status_code == 403   # otro negocio
    assert report(client, owner, **{"from": "2026-02-01", "to": "2026-01-01"}).status_code == 422
    assert report(client, owner, tz="Marte/Olimpo").status_code == 422
    assert report(client, owner, **{"from": "2020-01-01", "to": "2026-12-31"}).status_code == 422


def test_informe_atribuye_ventas_servicio_y_cobro(client):
    waiter, kitchen, cashier, owner = (login(client, "la-esquina", w) for w in ("camarero", "cocina", "caja", "dueno"))
    before = report(client, owner).json()
    # Mesa 6: 2 croquetas (cocina, 19,00 €) + 2 cañas (barra, 5,00 €), cobrado en tarjeta
    tickets = order(client, waiter, table="Mesa 6", lines=[{"itemId": "croquetas", "qty": 2}, {"itemId": "cana", "qty": 2}]).json()
    for t in tickets:
        for st, h in (("preparing", kitchen), ("ready", kitchen), ("delivered", waiter)):
            assert client.post(f"/api/t/la-esquina/orders/{t['number']}/status", json={"status": st}, headers=h).status_code == 200
    assert client.post(f"/api/t/la-esquina/accounts/{tickets[0]['accountId']}/pay", json={"method": "card"}, headers=cashier).status_code == 200
    after = report(client, owner).json()

    assert after["totals"]["revenue"] - before["totals"]["revenue"] == 2400
    assert after["totals"]["accounts"] - before["totals"]["accounts"] == 1
    assert after["totals"]["card"] - before["totals"]["card"] == 2400
    assert after["totals"]["tickets"] - before["totals"]["tickets"] == 2
    # ventas por día / hora suman lo mismo que el total
    assert sum(d["revenue"] for d in after["byDay"]) == after["totals"]["revenue"]
    assert sum(h["revenue"] for h in after["byHour"]) == after["totals"]["revenue"]
    assert sum(d["revenue"] for d in after["byWeekday"]) == after["totals"]["revenue"]
    # productos
    cro = next(i for i in after["items"] if i["itemId"] == "croquetas")
    cro0 = next((i for i in before["items"] if i["itemId"] == "croquetas"), {"qty": 0, "revenue": 0})
    assert cro["qty"] - cro0["qty"] == 2 and cro["revenue"] - cro0["revenue"] == 1900
    assert {c["category"] for c in after["categories"]} >= {"entrantes", "bebidas"}
    # personas: vendió y sirvió el camarero, cobró caja, preparó cocina
    w0 = next((w for w in before["waiters"] if w["name"] == "Lucía Martín"), {"revenue": 0, "delivered": 0})
    w1 = next(w for w in after["waiters"] if w["name"] == "Lucía Martín")
    assert w1["revenue"] - w0["revenue"] == 2400 and w1["delivered"] - w0["delivered"] == 2 and w1["avgServeMin"] is not None
    c0 = next((c for c in before["cashiers"] if c["name"] == "Pilar Vidal"), {"collected": 0})
    assert next(c for c in after["cashiers"] if c["name"] == "Pilar Vidal")["collected"] - c0["collected"] == 2400
    assert {s["station"] for s in after["stations"]} >= {"kitchen", "bar"}
    assert any(c["name"] == "Sergio Gil" for c in after["cooks"])
    assert any(t["table"] == "Mesa 6" for t in after["tables"])


def test_informe_no_mezcla_negocios_y_exporta_csv(client):
    owner_a, owner_b = login(client, "la-esquina", "dueno"), login(client, "burger-norte", "dueno")
    rb = report(client, owner_b, tenant="burger-norte").json()
    assert all(i["itemId"] not in ("croquetas", "cana") for i in rb["items"])          # nada de La Esquina en Burger Norte
    r = client.get("/api/t/la-esquina/reports/sales.csv", params={"from": _today(), "to": _today(), "tz": "UTC"}, headers=owner_a)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    lines = r.text.lstrip("﻿").strip().splitlines()
    assert lines[0].startswith("Cuenta;Fecha cobro") and len(lines) > 1
    assert any("Croquetas de jamón" in l and "Lucía Martín" in l for l in lines[1:])


# ---------- IVA ----------
def test_iva_editable_por_articulo_y_desglosado_en_informe(client):
    owner, waiter, cashier = (login(client, "la-esquina", w) for w in ("dueno", "camarero", "caja"))
    base = "/api/t/la-esquina/admin/menu"
    cana = next(i for i in client.get(base, headers=owner).json() if i["id"] == "cana")
    assert cana["vat"] == 10                                                  # por defecto, el 10 % de hostelería
    assert client.patch(f"{base}/cana", json={"vat": 7}, headers=owner).status_code == 422   # solo 0, 4, 10 o 21
    assert client.patch(f"{base}/cana", json={"vat": 21}, headers=owner).json()["vat"] == 21
    assert client.patch(f"{base}/cana", json={"vat": 10}, headers=waiter).status_code == 403

    assert client.post("/api/t/la-esquina/admin/tables", json={"name": "Mesa IVA"}, headers=owner).status_code in (200, 201)
    before = report(client, owner).json()
    # 2 cañas al 21 % (5,00 €) + 1 croqueta al 10 % (9,50 €) en una mesa nueva, sin cuentas previas
    tickets = order(client, waiter, table="Mesa IVA", lines=[{"itemId": "cana", "qty": 2}, {"itemId": "croquetas", "qty": 1}]).json()
    # cambiar el tipo DESPUÉS de vender no altera lo ya vendido (cada línea guarda su tipo)
    assert client.patch(f"{base}/cana", json={"vat": 10}, headers=owner).status_code == 200
    assert client.post(f"/api/t/la-esquina/accounts/{tickets[0]['accountId']}/pay", json={"method": "cash"}, headers=cashier).status_code == 200
    after = report(client, owner).json()
    by = lambda rep, r: next((v for v in rep["vat"] if v["rate"] == r), {"gross": 0, "base": 0, "tax": 0})
    d21 = by(after, 21)["gross"] - by(before, 21)["gross"]
    d10 = by(after, 10)["gross"] - by(before, 10)["gross"]
    assert d21 == 500 and d10 == 950
    for v in after["vat"]:
        assert v["base"] + v["tax"] == v["gross"]
    assert sum(v["gross"] for v in after["vat"]) == after["totals"]["revenue"]
    assert by(after, 21)["base"] == round(by(after, 21)["gross"] * 100 / 121)
    csv = client.get("/api/t/la-esquina/reports/sales.csv", params={"from": _today(), "to": _today(), "tz": "UTC"}, headers=owner).text
    assert "IVA %" in csv.splitlines()[0] and any(";21;" in l and "Caña" in l for l in csv.splitlines())
    new = client.post(base, json={"name": "Botella de vino (llevar)", "price": 1200, "category": "bebidas", "vat": 21}, headers=owner).json()
    assert new["vat"] == 21


# ---------- datos de ejemplo ----------
def test_personal_de_ejemplo_y_carta_completa(client):
    for tenant in ("la-esquina", "burger-norte"):
        owner = login(client, tenant, "dueno")
        team = client.get(f"/api/t/{tenant}/admin/staff", headers=owner).json()
        roles = [u["role"] for u in team]
        assert roles.count("waiter") == 4 and roles.count("kitchen") == 2 and roles.count("owner") == 1 and roles.count("cashier") == 1
        assert all(u["email"].endswith(f"@{tenant}.demo") for u in team)
        assert len(client.get(f"/api/t/{tenant}/admin/menu", headers=owner).json()) >= 35
    assert any(u["email"] == "lucia@la-esquina.demo" and u["name"] == "Lucía Martín" for u in client.get("/api/t/la-esquina/admin/staff", headers=login(client, "la-esquina", "dueno")).json())
    vat = {i["id"]: i["vat"] for i in client.get("/api/t/la-esquina/admin/menu", headers=login(client, "la-esquina", "dueno")).json()}
    assert vat["latallevar"] == 21 and vat["cana"] == 10


# ---------- categorías de la carta ----------
def test_categorias_editables(client):
    owner, waiter = login(client, "burger-norte", "dueno"), login(client, "burger-norte", "camarero")
    base = "/api/t/burger-norte/admin"
    cats = client.get(f"{base}/categories", headers=owner).json()
    assert [c["id"] for c in cats][:2] == ["entrantes", "principales"] and next(c for c in cats if c["id"] == "menus")["items"] == 3
    assert client.get(f"{base}/categories", headers=waiter).status_code == 403
    assert client.post(f"{base}/categories", json={"name": "Salsas"}, headers=waiter).status_code == 403

    new = client.post(f"{base}/categories", json={"name": "Cafés y tés", "station": "bar"}, headers=owner)
    assert new.status_code == 201 and new.json()["id"] == "cafes-y-tes" and new.json()["items"] == 0
    assert client.post(f"{base}/categories", json={"name": "cafés Y tés"}, headers=owner).status_code == 409   # nombre repetido

    # un artículo nuevo en esa categoría hereda su estación (barra)
    it = client.post(f"{base}/menu", json={"name": "Té verde", "price": 200, "category": "cafes-y-tes"}, headers=owner).json()
    assert it["station"] == "bar" and it["category"] == "cafes-y-tes"
    assert client.post(f"{base}/menu", json={"name": "X", "price": 1, "category": "no-existe"}, headers=owner).status_code == 422
    assert client.patch(f"{base}/menu/{it['id']}", json={"category": "no-existe"}, headers=owner).status_code == 422

    # la config que ven las pantallas trae las categorías en orden y el artículo ya está en el menú
    cfg = client.get("/api/t/burger-norte/config", headers=waiter).json()
    assert [c["id"] for c in cfg["categories"]][-1] == "cafes-y-tes" and any(i["id"] == it["id"] for i in cfg["menu"])

    # renombrar y reordenar
    assert client.patch(f"{base}/categories/cafes-y-tes", json={"name": "Infusiones"}, headers=owner).json()["name"] == "Infusiones"
    ids = [c["id"] for c in client.get(f"{base}/categories", headers=owner).json()]
    assert client.put(f"{base}/categories/order", json={"ids": ids[:-1]}, headers=owner).status_code == 422     # faltan categorías
    rev = client.put(f"{base}/categories/order", json={"ids": list(reversed(ids))}, headers=owner).json()
    assert [c["id"] for c in rev] == list(reversed(ids))

    # no se puede borrar una categoría con artículos; vacía, sí
    assert client.delete(f"{base}/categories/cafes-y-tes", headers=owner).status_code == 409
    assert client.delete(f"{base}/menu/{it['id']}", headers=owner).status_code == 204
    assert client.delete(f"{base}/categories/cafes-y-tes", headers=owner).status_code == 204
    assert client.delete(f"{base}/categories/cafes-y-tes", headers=owner).status_code == 404
    # y no se mezclan con las de otro negocio
    assert all(c["id"] != "cafes-y-tes" for c in client.get("/api/t/la-esquina/admin/categories", headers=login(client, "la-esquina", "dueno")).json())
    client.put(f"{base}/categories/order", json={"ids": ids}, headers=owner)


def test_informe_usa_nombres_de_categoria(client):
    owner = login(client, "la-esquina", "dueno")
    rep = client.get("/api/t/la-esquina/reports", params={"from": _today(), "to": _today(), "tz": "UTC"}, headers=owner).json()
    assert all("name" in c for c in rep["categories"])


# ---------- frontend servido por la API (Lightsail: un solo contenedor) ----------
def test_la_api_puede_servir_el_frontend(tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient as TC

    from app.static_site import mount_frontend

    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>CloudPOS</html>")
    (tmp_path / "assets" / "app-123.js").write_text("console.log(1)")
    (tmp_path / "manifest.webmanifest").write_text("{}")
    (tmp_path.parent / "secreto.txt").write_text("no debe salir")
    mini = FastAPI()

    @mini.get("/api/health")
    async def health():
        return {"status": "ok"}

    assert mount_frontend(mini, str(tmp_path)) is True
    assert mount_frontend(FastAPI(), str(tmp_path / "no-existe")) is False
    c = TC(mini)
    assert c.get("/api/health").json() == {"status": "ok"}                          # la API tiene prioridad
    assert "CloudPOS" in c.get("/").text and "CloudPOS" in c.get("/t/la-esquina/pos/orders").text   # rutas del front -> index
    js = c.get("/assets/app-123.js")
    assert js.status_code == 200 and "immutable" in js.headers["cache-control"]
    assert c.get("/manifest.webmanifest").status_code == 200
    assert c.get("/api/no-existe").status_code == 404 and c.get("/ws/x").status_code == 404   # 404 de la API, no index.html
    assert "no debe salir" not in c.get("/..%2Fsecreto.txt").text and "no debe salir" not in c.get("/assets/../../secreto.txt").text
