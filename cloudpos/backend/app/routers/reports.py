"""Informes y métricas del negocio (contabilidad y productividad). Solo propietario y administradores.

Criterio único: un informe cubre las CUENTAS COBRADAS dentro del periodo (por fecha de cobro); todo lo
demás (productos, camareros, cocina, mesas…) se calcula sobre los tickets de esas cuentas. Los días y las
horas se cuentan en la zona horaria del navegador (`tz`), no en la del servidor.
"""
import csv
import io
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..deps import ADMINS, tenant_db

router = APIRouter(prefix="/api/t/{tenant}/reports", tags=["informes"])
admin_db = tenant_db(*ADMINS)

def split_vat(gross: int, rate: int) -> tuple[int, int]:
    """El precio ya incluye IVA: devuelve (base imponible, cuota). Base redondeada al céntimo."""
    base = round(gross * 100 / (100 + rate))
    return base, gross - base


LATE_MIN = 10  # un ticket tarda demasiado si pasan más de estos minutos hasta que está listo


def _period(start: date, end: date, tz: str) -> tuple[ZoneInfo, datetime, datetime, int]:
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise HTTPException(422, "Zona horaria no válida")
    if end < start:
        raise HTTPException(422, "La fecha final es anterior a la inicial")
    days = (end - start).days + 1
    if days > 366:
        raise HTTPException(422, "El periodo máximo es de un año")
    s = datetime.combine(start, time.min, zone)
    e = datetime.combine(end + timedelta(days=1), time.min, zone)
    return zone, s, e, days


def _f(v, nd=1):
    return None if v is None else round(float(v), nd)


async def _totals(session: AsyncSession, s: datetime, e: datetime) -> dict:
    row = (
        await session.execute(
            text(
                """
                SELECT count(DISTINCT a.id) AS accounts, count(DISTINCT o.id) AS tickets,
                       coalesce(sum(l.price_cents * l.qty), 0)::bigint AS revenue,
                       coalesce(sum(l.qty), 0)::bigint AS items,
                       coalesce(sum(l.price_cents * l.qty) FILTER (WHERE a.payment_method = 'cash'), 0)::bigint AS cash,
                       coalesce(sum(l.price_cents * l.qty) FILTER (WHERE a.payment_method = 'card'), 0)::bigint AS card
                FROM accounts a
                JOIN orders o ON o.account_id = a.id
                JOIN order_lines l ON l.order_id = o.id
                WHERE a.paid_at >= :s AND a.paid_at < :e
                """
            ),
            {"s": s, "e": e},
        )
    ).one()
    stay = await session.scalar(
        text("SELECT avg(extract(epoch FROM a.paid_at - a.opened_at)) / 60 FROM accounts a WHERE a.paid_at >= :s AND a.paid_at < :e"),
        {"s": s, "e": e},
    )
    revenue, accounts = int(row.revenue), int(row.accounts)
    return {
        "revenue": revenue,
        "accounts": accounts,
        "tickets": int(row.tickets),
        "items": int(row.items),
        "cash": int(row.cash),
        "card": int(row.card),
        "avgTicket": round(revenue / accounts) if accounts else 0,
        "avgStayMin": _f(stay),
    }


@router.get("")
async def report(
    tenant: str,
    start: date = Query(alias="from"),
    end: date = Query(alias="to"),
    tz: str = "Europe/Madrid",
    session: AsyncSession = Depends(admin_db),
):
    zone, s, e, days = _period(start, end, tz)
    p = {"s": s, "e": e, "tz": tz}

    totals = await _totals(session, s, e)
    prev = await _totals(session, s - timedelta(days=days), s)
    pending = int(
        await session.scalar(
            text(
                """SELECT coalesce(sum(l.price_cents * l.qty), 0) FROM accounts a
                   JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                   WHERE a.paid_at IS NULL"""
            )
        )
    )

    # --- ventas por día (todos los días del periodo, también los vacíos), por hora y por día de la semana
    by_day_rows = (
        await session.execute(
            text(
                """SELECT (a.paid_at AT TIME ZONE :tz)::date AS day, count(DISTINCT a.id) AS accounts,
                          sum(l.price_cents * l.qty)::bigint AS revenue
                   FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                   WHERE a.paid_at >= :s AND a.paid_at < :e GROUP BY 1"""
            ),
            p,
        )
    ).all()
    by_day_map = {r.day: r for r in by_day_rows}
    by_day = []
    for i in range(days):
        d = start + timedelta(days=i)
        r = by_day_map.get(d)
        by_day.append({"day": d.isoformat(), "revenue": int(r.revenue) if r else 0, "accounts": int(r.accounts) if r else 0})

    hours = {h: {"hour": h, "revenue": 0, "tickets": 0} for h in range(24)}
    for r in (
        await session.execute(
            text(
                """SELECT extract(hour FROM o.created_at AT TIME ZONE :tz)::int AS h, count(DISTINCT o.id) AS tickets,
                          sum(l.price_cents * l.qty)::bigint AS revenue
                   FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                   WHERE a.paid_at >= :s AND a.paid_at < :e GROUP BY 1"""
            ),
            p,
        )
    ).all():
        hours[r.h] = {"hour": r.h, "revenue": int(r.revenue), "tickets": int(r.tickets)}

    weekdays = {d: {"dow": d, "revenue": 0, "accounts": 0} for d in range(1, 8)}
    for r in (
        await session.execute(
            text(
                """SELECT extract(isodow FROM a.paid_at AT TIME ZONE :tz)::int AS d, count(DISTINCT a.id) AS accounts,
                          sum(l.price_cents * l.qty)::bigint AS revenue
                   FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                   WHERE a.paid_at >= :s AND a.paid_at < :e GROUP BY 1"""
            ),
            p,
        )
    ).all():
        weekdays[r.d] = {"dow": r.d, "revenue": int(r.revenue), "accounts": int(r.accounts)}

    # --- IVA: el desglose por tipo (los precios de la carta ya lo incluyen)
    vat = []
    for r in (
        await session.execute(
            text(
                """SELECT l.vat_percent AS rate, sum(l.price_cents * l.qty)::bigint AS gross
                   FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                   WHERE a.paid_at >= :s AND a.paid_at < :e GROUP BY l.vat_percent ORDER BY l.vat_percent DESC"""
            ),
            p,
        )
    ).all():
        base, tax = split_vat(int(r.gross), int(r.rate))
        vat.append({"rate": int(r.rate), "gross": int(r.gross), "base": base, "tax": tax})

    # --- productos
    items = [
        {
            "itemId": r.item_id, "name": r.name, "category": r.category or "otros", "categoryName": r.category_name or "Otros", "station": r.station,
            "qty": int(r.qty), "revenue": int(r.revenue),
        }
        for r in (
            await session.execute(
                text(
                    """SELECT l.item_id, l.name, m.category, mc.name AS category_name, o.station, sum(l.qty) AS qty,
                              sum(l.price_cents * l.qty)::bigint AS revenue
                       FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                       LEFT JOIN menu_items m ON m.id = l.item_id
                       LEFT JOIN menu_categories mc ON mc.id = m.category
                       WHERE a.paid_at >= :s AND a.paid_at < :e
                       GROUP BY l.item_id, l.name, m.category, mc.name, o.station ORDER BY revenue DESC"""
                ),
                p,
            )
        ).all()
    ]
    cats: dict[str, dict] = {}
    for it in items:
        c = cats.setdefault(it["category"], {"category": it["category"], "name": it["categoryName"], "qty": 0, "revenue": 0})
        c["qty"] += it["qty"]
        c["revenue"] += it["revenue"]
    categories = sorted(cats.values(), key=lambda c: -c["revenue"])

    # --- equipo. Una fila por ticket de las cuentas cobradas; de ahí salen vendedores, cocina y servicio.
    tickets_cte = """
        WITH t AS (
            SELECT o.id, o.account_id, o.station, o.created_at, o.preparing_at, o.ready_at, o.delivered_at,
                   o.created_by, o.created_by_name, o.ready_by, o.ready_by_name, o.delivered_by, o.delivered_by_name,
                   sum(l.price_cents * l.qty)::bigint AS total, sum(l.qty) AS qty
            FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
            WHERE a.paid_at >= :s AND a.paid_at < :e GROUP BY o.id
        )
    """
    sold = (
        await session.execute(
            text(
                tickets_cte
                + """SELECT created_by AS uid, max(created_by_name) AS name, count(*) AS tickets,
                            count(DISTINCT account_id) AS accounts, sum(total) AS revenue, sum(qty) AS items
                     FROM t GROUP BY created_by"""
            ),
            p,
        )
    ).all()
    served = (
        await session.execute(
            text(
                tickets_cte
                + """SELECT delivered_by AS uid, max(delivered_by_name) AS name, count(*) AS delivered,
                            avg(extract(epoch FROM delivered_at - ready_at)) / 60 AS serve_min
                     FROM t WHERE delivered_by IS NOT NULL GROUP BY delivered_by"""
            ),
            p,
        )
    ).all()
    hours_rows = (
        await session.execute(
            text(
                """SELECT user_id AS uid, max(user_name) AS name, area,
                          sum(extract(epoch FROM least(coalesce(ended_at, now()), :e) - greatest(started_at, :s))) / 3600 AS h
                   FROM shifts WHERE started_at < :e AND coalesce(ended_at, now()) > :s GROUP BY user_id, area"""
            ),
            p,
        )
    ).all()
    floor_hours = {r.uid: float(r.h) for r in hours_rows if r.area == "floor"}

    waiters: dict = {}
    for r in sold:
        revenue = int(r.revenue)
        waiters[r.uid] = {
            "userId": r.uid, "name": r.name or "Sin asignar", "tickets": int(r.tickets), "accounts": int(r.accounts),
            "revenue": revenue, "items": int(r.items), "avgTicket": round(revenue / int(r.accounts)) if r.accounts else 0,
            "delivered": 0, "avgServeMin": None, "floorHours": None, "revenuePerHour": None,
        }
    for r in served:
        w = waiters.setdefault(
            r.uid,
            {"userId": r.uid, "name": r.name, "tickets": 0, "accounts": 0, "revenue": 0, "items": 0, "avgTicket": 0,
             "delivered": 0, "avgServeMin": None, "floorHours": None, "revenuePerHour": None},
        )
        w["delivered"], w["avgServeMin"] = int(r.delivered), _f(r.serve_min)
    for uid, w in waiters.items():
        fh = floor_hours.get(uid)
        if fh and fh > 0.05:
            w["floorHours"] = round(fh, 1)
            w["revenuePerHour"] = round(w["revenue"] / fh)
    waiters_list = sorted(waiters.values(), key=lambda w: -w["revenue"])

    cashiers = [
        {
            "userId": r.uid, "name": r.name or "Sin asignar", "accounts": int(r.accounts),
            "collected": int(r.collected), "cash": int(r.cash), "card": int(r.card),
        }
        for r in (
            await session.execute(
                text(
                    """SELECT a.paid_by AS uid, max(a.paid_by_name) AS name, count(DISTINCT a.id) AS accounts,
                              sum(l.price_cents * l.qty)::bigint AS collected,
                              coalesce(sum(l.price_cents * l.qty) FILTER (WHERE a.payment_method = 'cash'), 0)::bigint AS cash,
                              coalesce(sum(l.price_cents * l.qty) FILTER (WHERE a.payment_method = 'card'), 0)::bigint AS card
                       FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                       WHERE a.paid_at >= :s AND a.paid_at < :e GROUP BY a.paid_by ORDER BY collected DESC"""
                ),
                p,
            )
        ).all()
    ]

    stations = [
        {
            "station": r.station, "tickets": int(r.tickets),
            "avgWaitMin": _f(r.wait_min), "avgPrepMin": _f(r.prep_min), "avgTotalMin": _f(r.total_min),
            "avgServeMin": _f(r.serve_min),
            "lateRate": round(float(r.late) / int(r.done), 3) if r.done else None,
        }
        for r in (
            await session.execute(
                text(
                    tickets_cte
                    + f"""SELECT station, count(*) AS tickets,
                                 avg(extract(epoch FROM preparing_at - created_at)) / 60 AS wait_min,
                                 avg(extract(epoch FROM ready_at - preparing_at)) / 60 AS prep_min,
                                 avg(extract(epoch FROM ready_at - created_at)) / 60 AS total_min,
                                 avg(extract(epoch FROM delivered_at - ready_at)) / 60 AS serve_min,
                                 count(*) FILTER (WHERE ready_at IS NOT NULL) AS done,
                                 count(*) FILTER (WHERE ready_at - created_at > interval '{LATE_MIN} minutes') AS late
                          FROM t GROUP BY station ORDER BY station"""
                ),
                p,
            )
        ).all()
    ]
    cooks = [
        {"userId": r.uid, "name": r.name or "Sin asignar", "station": r.station, "tickets": int(r.tickets), "avgPrepMin": _f(r.prep_min)}
        for r in (
            await session.execute(
                text(
                    tickets_cte
                    + """SELECT ready_by AS uid, max(ready_by_name) AS name, station, count(*) AS tickets,
                                avg(extract(epoch FROM ready_at - preparing_at)) / 60 AS prep_min
                         FROM t WHERE ready_by IS NOT NULL GROUP BY ready_by, station ORDER BY tickets DESC"""
                ),
                p,
            )
        ).all()
    ]

    tables = [
        {
            "table": r.table_name, "accounts": int(r.accounts), "revenue": int(r.revenue),
            "avgTicket": round(int(r.revenue) / int(r.accounts)), "avgStayMin": _f(r.stay),
        }
        for r in (
            await session.execute(
                text(
                    """SELECT a.table_name, count(DISTINCT a.id) AS accounts, sum(l.price_cents * l.qty)::bigint AS revenue,
                              avg(extract(epoch FROM a.paid_at - a.opened_at)) / 60 AS stay
                       FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                       WHERE a.paid_at >= :s AND a.paid_at < :e GROUP BY a.table_name ORDER BY revenue DESC"""
                ),
                p,
            )
        ).all()
    ]
    staff_hours = sorted(
        [{"userId": r.uid, "name": r.name, "area": r.area, "hours": round(float(r.h), 1)} for r in hours_rows if r.h and r.h > 0.05],
        key=lambda x: (x["name"], x["area"]),
    )

    return {
        "range": {"from": start.isoformat(), "to": end.isoformat(), "days": days, "tz": tz},
        "totals": {**totals, "pending": pending},
        "previous": prev,
        "byDay": by_day,
        "byHour": list(hours.values()),
        "byWeekday": list(weekdays.values()),
        "vat": vat,
        "items": items,
        "categories": categories,
        "waiters": waiters_list,
        "cashiers": cashiers,
        "stations": stations,
        "cooks": cooks,
        "tables": tables,
        "staffHours": staff_hours,
        "lateMinutes": LATE_MIN,
    }


@router.get("/sales.csv")
async def sales_csv(
    tenant: str,
    start: date = Query(alias="from"),
    end: date = Query(alias="to"),
    tz: str = "Europe/Madrid",
    session: AsyncSession = Depends(admin_db),
):
    """Una fila por línea vendida de cada cuenta cobrada: para la gestoría o una hoja de cálculo."""
    zone, s, e, _ = _period(start, end, tz)
    rows = (
        await session.execute(
            text(
                """SELECT a.id AS account, a.paid_at, a.table_name, a.payment_method, a.paid_by_name,
                          o.number AS ticket, o.station, o.created_by_name, o.delivered_by_name,
                          l.name, l.qty, l.price_cents, l.vat_percent
                   FROM accounts a JOIN orders o ON o.account_id = a.id JOIN order_lines l ON l.order_id = o.id
                   WHERE a.paid_at >= :s AND a.paid_at < :e ORDER BY a.paid_at, o.number, l.id"""
            ),
            {"s": s, "e": e},
        )
    ).all()
    out = io.StringIO()
    w = csv.writer(out, delimiter=";")  # el punto y coma y la coma decimal abren bien en Excel en español
    w.writerow(["Cuenta", "Fecha cobro", "Hora cobro", "Mesa", "Método", "Cobró", "Ticket", "Estación", "Vendió", "Sirvió", "Artículo", "Cantidad", "Precio unitario", "Importe (IVA incl.)", "IVA %", "Base imponible", "Cuota IVA"])
    money = lambda c: f"{c / 100:.2f}".replace(".", ",")
    for r in rows:
        local = r.paid_at.astimezone(zone)
        w.writerow([
            r.account, local.strftime("%d/%m/%Y"), local.strftime("%H:%M"), r.table_name,
            {"cash": "Efectivo", "card": "Tarjeta"}.get(r.payment_method, ""), r.paid_by_name or "", r.ticket,
            {"kitchen": "Cocina", "bar": "Barra"}[r.station], r.created_by_name or "", r.delivered_by_name or "",
            r.name, r.qty, money(r.price_cents), money(r.price_cents * r.qty),
            r.vat_percent, money(split_vat(r.price_cents * r.qty, r.vat_percent)[0]), money(split_vat(r.price_cents * r.qty, r.vat_percent)[1]),
        ])
    body = "﻿" + out.getvalue()  # BOM para que Excel reconozca los acentos
    return Response(
        body, media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="ventas-{start}-{end}.csv"'},
    )
