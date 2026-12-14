import { useOutletContext } from 'react-router-dom'
import OfflineBanner from '../components/OfflineBanner'
import TvHeader from '../components/TvHeader'
import { elapsed } from '../lib/format'
import { useNow, useTitle } from '../lib/hooks'
import { setStatus, useLiveOrders } from '../lib/live'
import { useTvFit } from '../lib/tvfit'
import { safe } from '../lib/toast'
import { STATION_LABEL, type Order, type Station, type Tenant } from '../lib/types'

function Ticket({ order, now, tenantId }: { order: Order; now: number; tenantId: string }) {
  const { minutes, label } = elapsed(order.createdAt, now)
  const cooking = order.status === 'preparing'
  const late = minutes >= 10
  const timeClass = late ? ' is-late' : minutes >= 5 ? ' is-warn' : ''

  return (
    <article className="tv-ticket" aria-label={`Pedido ${order.number}, ${order.table}`}>
      <div className={`tv-ticket-bar${cooking ? ' is-cooking' : ''}`} />
      <div className="tv-ticket-top">
        <span className="tv-ticket-n tv-num">{order.number}</span>
        <span className="tv-ticket-table">{order.table}</span>
        <span className={`tv-ticket-time tv-num${timeClass}`} aria-label={`${minutes} minutos esperando`}>
          {label}
        </span>
      </div>
      <div className="tv-ticket-tags">
        <span className={`tv-tag${cooking ? ' is-cooking' : ''}`}>{cooking ? 'En preparación' : 'Nuevo'}</span>
        {late && <span className="tv-tag is-late">Retrasado</span>}
      </div>
      <ul className="tv-lines">
        {order.lines.map((l) => (
          <li key={l.itemId} className="tv-line">
            <span className="tv-line-q">{l.qty}</span>
            <span>{l.name}</span>
          </li>
        ))}
      </ul>
      {order.note && <p className="tv-note">Nota: {order.note}</p>}
      <div className="tv-actions">
        <button
          className={`tv-btn${cooking ? ' is-ready' : ''}`}
          onClick={() => safe(setStatus(tenantId, order.number, cooking ? 'ready' : 'preparing'))}
        >
          {cooking ? 'Pedido listo' : 'Empezar a preparar'}
        </button>
      </div>
    </article>
  )
}

/** Pantalla de preparación de una estación: la cocina ve solo la comida y la barra solo las bebidas. */
function StationBoard({ station }: { station: Station }) {
  const tenant = useOutletContext<Tenant>()
  const { orders, online } = useLiveOrders(tenant.id)
  const now = useNow()
  const title = STATION_LABEL[station]
  useTitle(`${title} · ${tenant.name}`)
  const active = orders
    .filter((o) => o.station === station && (o.status === 'received' || o.status === 'preparing'))
    .sort((a, b) => a.createdAt - b.createdAt)
  const { ref, fit } = useTvFit(active)

  return (
    <div className="tv tv-fixed">
      <OfflineBanner online={online} />
      <TvHeader
        tenant={tenant.name}
        title={title}
        count={active.length === 1 ? '1 pedido pendiente' : `${active.length} pedidos pendientes`}
      />
      <main id="main" className="tv-board" ref={ref}>
        {active.length === 0 ? (
          <p className="tv-empty">No hay pedidos pendientes. Los nuevos aparecerán aquí en cuanto se envíen desde sala.</p>
        ) : (
          <div className="tv-tickets" style={{ fontSize: fit.fontPx + 'px' }}>
            {active.map((o) => (
              <div key={o.id} className="tv-cell" style={{ width: fit.cellPx + 'px' }}>
                <Ticket order={o} now={now} tenantId={tenant.id} />
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  )
}

export default function Kds() {
  return <StationBoard station="kitchen" />
}

export function Bar() {
  return <StationBoard station="bar" />
}
