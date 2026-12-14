from datetime import datetime, timedelta, timezone

from sqlalchemy import or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Order
from .schemas import LineOut, OrderOut, ShiftSummary


def _ms(dt: datetime | None) -> int | None:
    return int(dt.timestamp() * 1000) if dt else None


def to_out(o: Order) -> OrderOut:
    return OrderOut(
        id=f"{o.tenant_id}-{o.number}",
        number=o.number,
        tenantId=o.tenant_id,
        accountId=o.account_id,
        station=o.station,  # type: ignore[arg-type]
        table=o.table_name,
        lines=[LineOut(itemId=l.item_id, name=l.name, price=l.price_cents, qty=l.qty) for l in o.lines],
        note=o.note,
        status=o.status,  # type: ignore[arg-type]
        createdAt=_ms(o.created_at),  # type: ignore[arg-type]
        updatedAt=_ms(o.updated_at),  # type: ignore[arg-type]
        paidAt=_ms(o.paid_at),
        paymentMethod=o.payment_method,  # type: ignore[arg-type]
    )


async def shift_orders(session: AsyncSession) -> list[Order]:
    """Tickets de cuentas aún abiertas y los de las últimas 24 h (el turno en curso)."""
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    stmt = (
        select(Order)
        .where(or_(Order.paid_at.is_(None), Order.created_at >= since))
        .order_by(Order.created_at, Order.id)
    )
    return list((await session.scalars(stmt)).all())


SUMMARY_SQL = text(
    """
    WITH t AS (
        SELECT a.paid_at, a.payment_method, sum(l.price_cents * l.qty)::bigint AS total
        FROM accounts a
        JOIN orders o ON o.account_id = a.id
        JOIN order_lines l ON l.order_id = o.id
        GROUP BY a.id
    )
    SELECT
        count(*) FILTER (WHERE paid_at IS NOT NULL)                                              AS paid_count,
        coalesce(sum(total) FILTER (WHERE paid_at IS NOT NULL AND payment_method = 'cash'), 0)   AS cash,
        coalesce(sum(total) FILTER (WHERE paid_at IS NOT NULL AND payment_method = 'card'), 0)   AS card,
        coalesce(sum(total) FILTER (WHERE paid_at IS NULL), 0)                                   AS pending
    FROM t
    """
)


async def shift_summary(session: AsyncSession) -> ShiftSummary:
    row = (await session.execute(SUMMARY_SQL)).one()
    collected = int(row.cash) + int(row.card)
    count = int(row.paid_count)
    return ShiftSummary(
        paidCount=count,
        collected=collected,
        cash=int(row.cash),
        card=int(row.card),
        average=round(collected / count) if count else 0,
        pending=int(row.pending),
    )
