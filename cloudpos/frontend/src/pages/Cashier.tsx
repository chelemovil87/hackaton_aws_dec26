import { useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import OfflineBanner from '../components/OfflineBanner'
import StatusPill from '../components/StatusPill'
import { buildAccounts, isOpen, type Account as AccountData } from '../lib/accounts'
import { clock, eur } from '../lib/format'
import { payAccount, useLiveOrders } from '../lib/live'
import { useTitle } from '../lib/hooks'
import { notifyError } from '../lib/toast'
import { STATION_LABEL, type PaymentMethod, type Tenant } from '../lib/types'

const METHOD: Record<PaymentMethod, string> = { cash: 'efectivo', card: 'tarjeta' }

/** Cuenta abierta de una mesa: suma de todas sus rondas. Solo se cierra al cobrarla, no al servirla. */
function Account({ account, tenantId }: { account: AccountData; tenantId: string }) {
  const [confirming, setConfirming] = useState<PaymentMethod | null>(null)
  const [busy, setBusy] = useState(false)

  const pay = async (method: PaymentMethod) => {
    setBusy(true)
    try {
      await payAccount(tenantId, account.id, method)
    } catch (e) {
      notifyError(e instanceof Error ? e.message : 'No se pudo cobrar')
      setBusy(false)
      setConfirming(null)
    }
  }

  return (
    <li className="panel p-4">
      <div className="flex flex-wrap items-baseline">
        <span className="mr-3 text-2xl font-bold">{account.table}</span>
        <span className="text-sm text-muted">
          abierta desde las {clock(account.openedAt)} · {account.orders.length} {account.orders.length === 1 ? 'ticket' : 'tickets'}
        </span>
        <span className="num ml-auto text-4xl">{eur(account.total)}</span>
      </div>

      <ul className="mt-3 text-muted">
        {account.lines.map((l) => (
          <li key={l.itemId} className="flex justify-between py-0.5">
            <span>
              {l.qty}× {l.name}
            </span>
            <span>{eur(l.qty * l.price)}</span>
          </li>
        ))}
      </ul>

      <ul className="mt-3 flex flex-wrap" aria-label="Estado de los tickets">
        {account.orders.map((o) => (
          <li key={o.id} className="mb-1 mr-3 flex items-center text-sm">
            <span className="mr-1.5 font-semibold">{STATION_LABEL[o.station]}</span>
            <StatusPill status={o.status} />
          </li>
        ))}
      </ul>

      {confirming ? (
        <div className="mt-4 rounded-lg bg-cream p-3" role="group" aria-label="Confirmar cobro">
          <p className="font-bold">
            ¿Cobrar {eur(account.total)} en {METHOD[confirming]} y cerrar la cuenta de {account.table}?
          </p>
          {account.unserved > 0 && (
            <p role="alert" className="mt-1 font-semibold text-warn">
              Aviso: quedan {account.unserved} {account.unserved === 1 ? 'ticket' : 'tickets'} sin servir en esta mesa.
            </p>
          )}
          <div className="mt-2 flex">
            <button className="btn btn-primary mr-2 flex-1" disabled={busy} onClick={() => void pay(confirming)}>
              Confirmar cobro
            </button>
            <button className="btn btn-secondary flex-1" disabled={busy} onClick={() => setConfirming(null)}>
              Cancelar
            </button>
          </div>
        </div>
      ) : (
        <div className="mt-4 flex">
          <button className="btn btn-secondary mr-2 flex-1" onClick={() => setConfirming('cash')}>
            Cobrar en efectivo
          </button>
          <button className="btn btn-primary flex-1" onClick={() => setConfirming('card')}>
            Cobrar con tarjeta
          </button>
        </div>
      )}
    </li>
  )
}

export default function Cashier() {
  const tenant = useOutletContext<Tenant>()
  const { orders, online } = useLiveOrders(tenant.id)
  useTitle(`Caja · ${tenant.name}`)

  const accounts = buildAccounts(orders)
  const open = accounts.filter(isOpen).sort((a, b) => a.openedAt - b.openedAt)
  const paid = accounts.filter((a) => !isOpen(a)).sort((a, b) => (b.paidAt ?? 0) - (a.paidAt ?? 0))

  const sum = (list: AccountData[]) => list.reduce((s, a) => s + a.total, 0)
  const cash = sum(paid.filter((a) => a.paymentMethod === 'cash'))
  const card = sum(paid.filter((a) => a.paymentMethod === 'card'))
  const collected = cash + card
  const average = paid.length ? Math.round(collected / paid.length) : 0

  return (
    <main id="main" tabIndex={-1} className="mx-auto grid w-full max-w-7xl flex-1 gap-6 px-4 py-4 lg:grid-cols-[minmax(0,1fr)_23rem] lg:items-start">
      <OfflineBanner online={online} />
      <h1 className="sr-only">Caja</h1>

      <aside aria-labelledby="shift" className="rounded-xl bg-khaki p-5 text-cream lg:sticky lg:top-4 lg:order-2">
        <h2 id="shift" className="text-xl font-bold">
          Arqueo del turno
        </h2>
        <div className="num mt-3 text-6xl text-paper">{eur(collected)}</div>
        <p>
          {paid.length} {paid.length === 1 ? 'cuenta cobrada' : 'cuentas cobradas'}
        </p>
        <dl className="mt-5 border-t border-sage pt-4">
          <Row label="Efectivo" value={eur(cash)} />
          <Row label="Tarjeta" value={eur(card)} />
          <Row label="Ticket medio" value={eur(average)} />
          <Row label="Pendiente de cobro" value={eur(sum(open))} />
        </dl>
        {paid.length > 0 && (
          <>
            <h3 className="mt-6 font-bold">Últimos cobros</h3>
            <ul className="mt-2 text-sm">
              {paid.slice(0, 6).map((a) => (
                <li key={a.id} className="flex justify-between py-0.5">
                  <span>
                    {clock(a.paidAt ?? 0)} · {a.table} · {a.paymentMethod ? METHOD[a.paymentMethod] : ''}
                  </span>
                  <span>{eur(a.total)}</span>
                </li>
              ))}
            </ul>
          </>
        )}
      </aside>

      <section aria-labelledby="open" className="lg:order-1">
        <h2 id="open" className="text-2xl font-bold">
          Cuentas abiertas
        </h2>
        <p className="mt-1 text-sm text-muted">Cada mesa tiene una sola cuenta: suma todas sus rondas y se cierra al cobrarla.</p>
        {open.length === 0 ? (
          <p className="mt-4 rounded-lg bg-cream p-4 text-muted">No hay cuentas pendientes de cobro.</p>
        ) : (
          <ul className="mt-4 space-y-4">
            {open.map((a) => (
              <Account key={a.id} account={a} tenantId={tenant.id} />
            ))}
          </ul>
        )}
      </section>
    </main>
  )
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between py-1">
      <dt>{label}</dt>
      <dd className="font-bold text-paper">{value}</dd>
    </div>
  )
}
