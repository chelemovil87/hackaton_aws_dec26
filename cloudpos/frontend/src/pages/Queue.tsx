import { useOutletContext } from 'react-router-dom'
import OfflineBanner from '../components/OfflineBanner'
import TvHeader from '../components/TvHeader'
import { useTitle } from '../lib/hooks'
import { useLiveOrders } from '../lib/live'
import { STATION_LABEL, type Order, type Tenant } from '../lib/types'

function Tag({ order }: { order: Order }) {
  return (
    <>
      <span className="tv-num">{order.table}</span>
      <span className="tv-queue-station">{STATION_LABEL[order.station]}</span>
    </>
  )
}

export default function Queue() {
  const tenant = useOutletContext<Tenant>()
  const { orders, online } = useLiveOrders(tenant.id)
  useTitle(`Para servir · ${tenant.name}`)
  const byNumber = (a: { number: number }, b: { number: number }) => a.number - b.number
  const preparing = orders.filter((o) => o.status === 'received' || o.status === 'preparing').sort(byNumber)
  const ready = orders.filter((o) => o.status === 'ready').sort(byNumber)

  return (
    <div className="tv">
      <OfflineBanner online={online} />
      <TvHeader tenant={tenant.name} title="Para servir" />
      <main id="main" className="tv-queue">
        <section className="tv-queue-left" aria-labelledby="preparing">
          <h2 id="preparing">En preparación</h2>
          {preparing.length === 0 ? (
            <p className="tv-queue-none">Nada en preparación</p>
          ) : (
            <ul className="tv-queue-list">
              {preparing.map((o) => (
                <li key={o.id} className="tv-queue-prep">
                  <Tag order={o} />
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="tv-queue-right" aria-labelledby="ready" aria-live="polite">
          <h2 id="ready">Listo: llévalo a la mesa</h2>
          {ready.length === 0 ? (
            <p className="tv-queue-none">Todavía no hay nada listo</p>
          ) : (
            <ul className="tv-queue-list">
              {ready.map((o) => (
                <li key={o.id} className="tv-queue-ready">
                  <Tag order={o} />
                </li>
              ))}
            </ul>
          )}
        </section>
      </main>
    </div>
  )
}
