"""Histórico de ventas de ejemplo para enseñar los informes (solo desarrollo y demos).

    python -m app.demo_data [negocio] [días] [--force]     (sin negocio: los dos de ejemplo; 90 días por defecto)

Genera N días de cuentas cobradas con rondas de cocina y barra, tiempos de preparación y servicio,
4 camareros con distinto rendimiento, 2 cocineros que se turnan cocina y barra, cobros en caja y fichajes. Es aleatorio pero reproducible
(semilla fija). Con --force borra antes los pedidos y cuentas de ese negocio (los fichajes no se borran: se generan solo si aún no hay).
Los datos son inventados: no representan ninguna actividad real.
"""
import asyncio
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from .db import SessionLocal, tenant_scope
from .demo import STAFF, email_of, seed_demo_users
from .models import User

TZ = ZoneInfo("Europe/Madrid")

# Rendimiento de cada camarero, por orden de aparición en demo.STAFF: (probabilidad de vender una ronda extra, minutos medios en servir)
WAITER_PROFILES = {
    "la-esquina": [(0.45, 2.0), (0.10, 4.8), (0.30, 2.8), (0.20, 3.6)],
    "burger-norte": [(0.35, 2.2), (0.50, 1.8), (0.15, 3.9), (0.28, 2.6)],
}
# Cómo funciona cada negocio: cuentas al día, minutos de preparación en cocina y barra, estancia y mesas por defecto
PARAMS = {
    "la-esquina": dict(base=30, kitchen_min=5.5, bar_min=2.3, stay=(20, 55)),
    "burger-norte": dict(base=44, kitchen_min=3.6, bar_min=1.6, stay=(12, 32)),
}
POPULARITY = {
    # La Esquina
    "Caña": 10, "Refresco": 5, "Copa de vino": 6, "Agua": 4, "Doble de cerveza": 5, "Cerveza sin alcohol": 1.5, "Tinto de verano": 4,
    "Vermut": 2, "Café solo": 3, "Café con leche": 3, "Infusión": 1, "Zumo de naranja": 1.5, "Gin-tonic": 2, "Copa combinada": 2,
    "Botella de vino de la casa": 1.2, "Botella de vino (para llevar)": 0.2, "Refresco en lata (para llevar)": 0.3,
    "Croquetas de jamón": 8, "Patatas bravas": 9, "Ensalada de tomate": 3, "Ensaladilla rusa": 5, "Pimientos de Padrón": 4,
    "Calamares a la romana": 5, "Gambas al ajillo": 3, "Pulpo a la gallega": 2, "Jamón ibérico": 3, "Tabla de quesos": 2,
    "Huevos rotos con jamón": 4, "Pan con tomate": 3,
    "Hamburguesa de ternera": 6, "Bacalao a la brasa": 2, "Tortilla de patata": 5, "Entrecot de ternera": 1.5, "Secreto ibérico": 2,
    "Merluza a la plancha": 2, "Paella de marisco": 2, "Espaguetis carbonara": 2, "Bocadillo de calamares": 4, "Menú del día (con bebida)": 6,
    "Tarta de queso": 3, "Flan casero": 1.5, "Torrija caramelizada": 1.5, "Arroz con leche": 1, "Helado artesano": 1.5,
    "Coulant de chocolate": 1.5, "Fruta del tiempo": 0.8,
    # Burger Norte
    "Cola": 10, "Batido": 4, "Cola zero": 5, "Refresco de naranja": 3, "Cerveza": 4, "Té helado": 2,
    "Limonada": 2, "Café": 2, "Cerveza (para llevar)": 0.3,
    "Aros de cebolla": 6, "Nuggets (6)": 6, "Patatas fritas": 9, "Patatas deluxe con salsa": 5, "Alitas de pollo (8)": 4,
    "Fingers de queso (5)": 3, "Nachos con queso y guacamole": 2.5, "Ensalada del huerto": 1,
    "Menú clásico": 8, "Doble queso": 7, "Pollo crujiente": 5, "Bacon cheese": 5, "Burger BBQ": 4, "Veggie de garbanzos": 1.5,
    "Smash burger": 5, "Burger picante": 3, "Hot dog": 2, "Wrap de pollo": 2, "Menú infantil": 2, "Menú doble queso": 4,
    "Helado": 3, "Brownie": 3, "Cookie de chocolate": 2, "Sundae de fresa": 1.5, "Donut glaseado": 1.5,
}
DAY_FACTOR = [0.70, 0.75, 0.85, 0.95, 1.25, 1.45, 1.10]  # lunes … domingo


def _hour_of_day(rng: random.Random) -> float:
    r = rng.random()
    if r < 0.45:
        return min(max(rng.gauss(14.0, 0.6), 12.5), 16.0)
    if r < 0.85:
        return min(max(rng.gauss(21.2, 0.7), 19.5), 23.4)
    return rng.uniform(9.0, 12.0) if rng.random() < 0.5 else rng.uniform(17.0, 19.5)


def _peak(hour: float) -> float:
    return 1.4 if 13.3 <= hour <= 15.0 or 20.6 <= hour <= 22.3 else 1.0


async def _staff_ids(tenant: str) -> dict[str, int]:
    """{correo: user_id} del personal de ejemplo (crea las cuentas si aún no existen)."""
    await seed_demo_users()
    async with SessionLocal() as s:
        mails = [email_of(tenant, prefix) for _, prefix, _ in STAFF[tenant]]
        rows = (await s.execute(select(User.email, User.id).where(User.email.in_(mails)))).all()
    return dict(rows)


async def generate(tenant: str, days: int, force: bool) -> None:
    if os.getenv("ENVIRONMENT") == "production":
        raise SystemExit("Los datos de ejemplo no se generan en producción.")
    rng = random.Random(20261213)
    if tenant not in STAFF:
        raise SystemExit(f"No hay personal de ejemplo para «{tenant}». Negocios con datos de ejemplo: {', '.join(STAFF)}.")
    ids = await _staff_ids(tenant)
    staff = {name: ids[email_of(tenant, prefix)] for _, prefix, name in STAFF[tenant]}
    waiters = [n for r, _, n in STAFF[tenant] if r == "waiter"]
    cooks = [n for r, _, n in STAFF[tenant] if r == "kitchen"]
    cashier = next(n for r, _, n in STAFF[tenant] if r == "cashier")
    profile = dict(zip(waiters, WAITER_PROFILES[tenant]))
    cfg = PARAMS[tenant]

    async with tenant_scope(tenant) as s:
        existing = await s.scalar(text("SELECT count(*) FROM accounts WHERE paid_at IS NOT NULL"))
        if existing and not force:
            raise SystemExit(f"{tenant} ya tiene {existing} cuentas cobradas. Usa --force para sustituirlas por datos de ejemplo.")
        if force:
            # los fichajes no se borran (la app no tiene permiso, a propósito): se generan solo si aún no hay
            for t in ("order_lines", "orders", "accounts"):
                await s.execute(text(f"DELETE FROM {t}"))
            await s.execute(text("UPDATE order_counters SET last_number = 0"))
        menu = (await s.execute(text("SELECT id, name, price_cents, category, station, vat_percent FROM menu_items WHERE active ORDER BY position"))).all()
        tables = list((await s.scalars(text("SELECT name FROM dining_tables ORDER BY position"))).all())
        if not menu or not tables:
            raise SystemExit("El negocio no tiene carta o mesas.")
        has_shifts = bool(await s.scalar(text("SELECT count(*) FROM shifts WHERE started_at < now() - interval '1 day'")))
        drinks = [m for m in menu if m.station == "bar"]
        food = [m for m in menu if m.station == "kitchen" and m.category != "postres"]
        desserts = [m for m in menu if m.category == "postres"]
        dw = lambda lst: [POPULARITY.get(m.name, 3) for m in lst]
        table_w = [30 if t.lower().startswith("para llevar") else 18 if t.lower().startswith("barra") else 12 if t.lower().startswith("terraza") else 10 for t in tables]

        now = datetime.now(timezone.utc)
        today = now.astimezone(TZ).date()
        number = 0
        n_accounts = 0
        for back in range(days, -1, -1):
            day = today - timedelta(days=back)
            growth = 1 + 0.15 * (days - back) / max(days, 1)
            count = int(round(cfg["base"] * DAY_FACTOR[day.weekday()] * growth * rng.uniform(0.85, 1.15)))
            n_crew = 3 if day.weekday() >= 4 else 2  # viernes a domingo refuerzan
            lunch_crew = rng.sample(waiters, n_crew)
            dinner_crew = rng.sample(waiters, n_crew)
            # dos cocineros: uno en cocina y otro en barra, y se turnan al azar
            lc, dc = rng.sample(cooks, 2), rng.sample(cooks, 2)
            crews = {"lunch": {"kitchen": lc[0], "bar": lc[1]}, "dinner": {"kitchen": dc[0], "bar": dc[1]}}

            # fichajes del día (tramos cerrados, salvo que sigan en curso hoy)
            def shift(name: str, area: str, h0: float, h1: float):
                a = datetime.combine(day, datetime.min.time(), TZ) + timedelta(hours=h0 + rng.uniform(-0.2, 0.1))
                b = datetime.combine(day, datetime.min.time(), TZ) + timedelta(hours=h1 + rng.uniform(-0.1, 0.4))
                if a.astimezone(timezone.utc) >= now:
                    return None
                return (name, area, a.astimezone(timezone.utc), min(b.astimezone(timezone.utc), now))

            shifts = [shift(w, "floor", 12.2, 16.6) for w in lunch_crew] + [shift(w, "floor", 19.4, 23.9) for w in dinner_crew]
            shifts += [shift(cashier, "cashier", 12.2, 16.6), shift(cashier, "cashier", 19.4, 23.9)]
            for area in ("kitchen", "bar"):
                shifts += [shift(crews["lunch"][area], area, 12.0, 16.5), shift(crews["dinner"][area], area, 19.3, 23.8)]
            for sh in [] if has_shifts else filter(None, shifts):
                await s.execute(
                    text("INSERT INTO shifts (tenant_id, user_id, user_name, area, started_at, ended_at) VALUES (:t,:u,:n,:a,:s,:e)"),
                    {"t": tenant, "u": staff[sh[0]], "n": sh[0], "a": sh[1], "s": sh[2], "e": sh[3]},
                )

            plans = []
            for _ in range(count):
                h = _hour_of_day(rng)
                opened = datetime.combine(day, datetime.min.time(), TZ) + timedelta(hours=h)
                crew = lunch_crew if h < 17 else dinner_crew if h >= 19 else waiters
                plans.append((opened.astimezone(timezone.utc), h, rng.choice(crew)))
            plans.sort()

            for opened, h, waiter in plans:
                upsell, serve_mean = profile[waiter]
                guests = rng.choices([1, 2, 3, 4, 5], [0.15, 0.4, 0.2, 0.2, 0.05])[0]
                table = rng.choices(tables, table_w)[0]
                rounds: list[list[tuple]] = []
                first = [(m, rng.choice([1, 1, 2])) for m in set(rng.choices(drinks, dw(drinks), k=max(1, round(guests * rng.uniform(0.8, 1.3)))))]
                eat = max(0, guests + rng.choice([-1, 0, 0, 1]))
                first += [(m, 1) for m in set(rng.choices(food, dw(food), k=eat))] if eat else []
                rounds.append(first)
                if rng.random() < 0.55:
                    r2 = [(m, 1) for m in set(rng.choices(drinks, dw(drinks), k=max(1, round(guests * rng.uniform(0.6, 1.2)))))]
                    if rng.random() < 0.35:
                        r2 += [(m, 1) for m in set(rng.choices(food, dw(food), k=rng.randint(1, 2)))]
                    rounds.append(r2)
                if rng.random() < 0.20:
                    rounds.append([(m, 1) for m in set(rng.choices(drinks, dw(drinks), k=max(1, guests // 2)))])
                if desserts and rng.random() < upsell:  # el camarero que vende más ofrece postre y otra copa
                    rounds.append([(rng.choices(desserts, dw(desserts))[0], max(1, guests // 2))])

                peak = _peak(h)
                acc_id = None
                last_delivery = opened
                tickets = []
                at = opened
                for ri, lines in enumerate(rounds):
                    if ri:
                        at = at + timedelta(minutes=rng.uniform(18, 35))
                    for station in ("kitchen", "bar"):
                        part = [(m, q) for m, q in lines if m.station == station]
                        if not part:
                            continue
                        created = at + timedelta(seconds=rng.uniform(0, 40))
                        if station == "kitchen":
                            wait, prep = rng.uniform(0.3, 2.2) * peak, max(2.0, rng.gauss(cfg["kitchen_min"] * peak, 2.0))
                        else:
                            wait, prep = rng.uniform(0.1, 0.9) * peak, max(0.7, rng.gauss(cfg["bar_min"] * peak, 0.9))
                        cook = crews["lunch" if h < 17 else "dinner"][station]
                        started = created + timedelta(minutes=wait)
                        ready = started + timedelta(minutes=prep)
                        serve = max(0.5, rng.gauss(serve_mean * (1.2 if peak > 1 else 1.0), 1.2))
                        delivered = ready + timedelta(minutes=serve)
                        deliverer = waiter if rng.random() < 0.8 else rng.choice([w for w in waiters if w != waiter])
                        tickets.append((station, part, created, started, ready, cook, delivered, deliverer))
                        last_delivery = max(last_delivery, delivered)
                if table.lower().startswith("para llevar"):
                    stay_extra = rng.uniform(2, 8)
                elif table.lower().startswith("barra"):
                    stay_extra = rng.uniform(5, 20)
                else:
                    stay_extra = rng.uniform(*cfg["stay"])
                paid = last_delivery + timedelta(minutes=stay_extra)
                if paid > now - timedelta(minutes=1):
                    continue  # esa cuenta todavía estaría abierta: no se genera
                acc_id = await s.scalar(
                    text(
                        """INSERT INTO accounts (tenant_id, table_name, opened_at, paid_at, payment_method, paid_by, paid_by_name)
                           VALUES (:t, :m, :o, :p, :pm, :u, :un) RETURNING id"""
                    ),
                    {"t": tenant, "m": table, "o": opened, "p": paid, "pm": "card" if rng.random() < 0.62 else "cash", "u": staff[cashier], "un": cashier},
                )
                n_accounts += 1
                for station, part, created, started, ready, cook, delivered, deliverer in tickets:
                    number += 1
                    oid = await s.scalar(
                        text(
                            """INSERT INTO orders (tenant_id, account_id, number, table_name, station, status, payment_method, created_at,
                                   updated_at, paid_at, created_by, created_by_name, preparing_at, ready_at, ready_by, ready_by_name,
                                   delivered_at, delivered_by, delivered_by_name)
                               VALUES (:t, :a, :n, :m, :st, 'delivered', (SELECT payment_method FROM accounts WHERE id = :a), :c,
                                   :d, :p, :u, :un, :s, :r, :cu, :cn, :d, :du, :dn) RETURNING id"""
                        ),
                        {
                            "t": tenant, "a": acc_id, "n": number, "m": table, "st": station, "c": created, "d": delivered, "p": paid,
                            "u": staff[waiter], "un": waiter, "s": started, "r": ready, "cu": staff[cook], "cn": cook,
                            "du": staff[deliverer], "dn": deliverer,
                        },
                    )
                    await s.execute(
                        text("INSERT INTO order_lines (tenant_id, order_id, item_id, name, price_cents, vat_percent, qty) VALUES (:t, :o, :i, :n, :p, :v, :q)"),
                        [{"t": tenant, "o": oid, "i": m.id, "n": m.name, "p": m.price_cents, "v": m.vat_percent, "q": q} for m, q in part],
                    )
        await s.execute(text("UPDATE order_counters SET last_number = :n"), {"n": number})
        await s.commit()
    print(f"{tenant}: generadas {n_accounts} cuentas cobradas ({number} tickets) de los últimos {days} días.")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    async def main() -> None:
        # sin negocio: genera los de ejemplo (La Esquina y Burger Norte)
        for t in [args[0]] if args else list(STAFF):
            await generate(t, int(args[1]) if len(args) > 1 else 90, "--force" in sys.argv)

    asyncio.run(main())
