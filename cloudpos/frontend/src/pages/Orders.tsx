import { useEffect, useMemo, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import OfflineBanner from '../components/OfflineBanner'
import { eur } from '../lib/format'
import { buildAccounts, isOpen } from '../lib/accounts'
import { createRound, setStatus, useLiveOrders } from '../lib/live'
import { notifyError, safe } from '../lib/toast'
import { STATION_LABEL, STATUS_LABEL, type Category, type Station, type Tenant } from '../lib/types'

export default function Orders() {
  const tenant = useOutletContext<Tenant>()
  const { orders, online } = useLiveOrders(tenant.id)
  const [view, setView] = useState<'new' | 'serve'>('new')
  const [step, setStep] = useState<'menu' | 'cart'>('menu') // solo cambia algo en móvil
  const [table, setTable] = useState(tenant.tables[0])
  // solo las categorías que tienen algo disponible (si no hay ninguna, se muestran todas)
  const cats = useMemo(() => {
    const used = tenant.categories.filter((c) => tenant.menu.some((i) => i.category === c.id))
    return used.length ? used : tenant.categories
  }, [tenant.categories, tenant.menu])
  const [chosen, setCat] = useState<Category>('')
  const cat = cats.some((c) => c.id === chosen) ? chosen : cats[0]?.id ?? ''
  const [cart, setCart] = useState<Record<string, number>>({})
  const [note, setNote] = useState('')
  const [sent, setSent] = useState<string | null>(null)
  const [sending, setSending] = useState(false)

  useEffect(() => {
    if (!sent) return
    const id = setTimeout(() => setSent(null), 6000)
    return () => clearTimeout(id)
  }, [sent])

  const toServe = orders.filter((o) => o.status === 'ready')
  // Cuentas abiertas por mesa: una mesa sigue con su cuenta hasta que caja la cobra, aunque ya se haya servido todo.
  const openByTable = useMemo(() => {
    const m = new Map<string, ReturnType<typeof buildAccounts>[number]>()
    buildAccounts(orders).filter(isOpen).forEach((a) => m.set(a.table, a))
    return m
  }, [orders])
  const account = openByTable.get(table)
  const lines = useMemo(
    () => tenant.menu.filter((i) => cart[i.id]).map((i) => ({ itemId: i.id, name: i.name, price: i.price, qty: cart[i.id], station: i.station })),
    [cart, tenant.menu],
  )
  const count = lines.reduce((s, l) => s + l.qty, 0)
  const total = lines.reduce((s, l) => s + l.qty * l.price, 0)
  const stations = Array.from(new Set(lines.map((l) => l.station))) as Station[]
  const sendLabel = stations.length === 0 ? 'Enviar pedido' : `Enviar a ${stations.map((s) => STATION_LABEL[s].toLowerCase()).join(' y ')}`

  const change = (id: string, delta: number) =>
    setCart((c) => {
      const qty = Math.max(0, (c[id] ?? 0) + delta)
      const next = { ...c }
      if (qty === 0) delete next[id]
      else next[id] = qty
      return next
    })

  const send = async () => {
    setSending(true)
    try {
      const tickets = await createRound(tenant.id, table, lines.map((l) => ({ itemId: l.itemId, qty: l.qty })), note.trim() || undefined)
      setCart({})
      setNote('')
      setStep('menu')
      setSent(`${table}: enviado a ${tickets.map((t) => STATION_LABEL[t.station].toLowerCase()).join(' y ')}. La cuenta sigue abierta.`)
    } catch (e) {
      notifyError(e instanceof Error ? e.message : 'No se pudo enviar el pedido')
    } finally {
      setSending(false)
    }
  }

  return (
    <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-4">
      <OfflineBanner online={online} />
      <h1 className="sr-only">Comandas</h1>

      <div role="group" aria-label="Vista" className="flex">
        <button className="chip rounded-r-none" aria-pressed={view === 'new'} onClick={() => setView('new')}>
          Nuevo pedido
        </button>
        <button className="chip -ml-0.5 rounded-l-none" aria-pressed={view === 'serve'} onClick={() => setView('serve')}>
          Para servir{toServe.length > 0 && <span className="num ml-2 text-lg">{toServe.length}</span>}
        </button>
      </div>

      {sent && (
        <p role="status" className="mt-3 rounded-xl bg-ready p-3 font-semibold text-paper">
          {sent}
        </p>
      )}

      {view === 'new' ? (
        <div className="mt-4 md:grid md:grid-cols-[minmax(18rem,23rem)_minmax(0,1fr)] md:items-start md:gap-6">
          {/* Pedido actual: columna izquierda en tablet, segundo paso en móvil */}
          <section aria-labelledby="cart-title" className={`panel p-4 ${step === 'cart' ? 'block' : 'hidden'} md:sticky md:top-4 md:block`}>
            <div className="flex items-center">
              <h2 id="cart-title" className="text-xl font-bold">
                Pedido actual
              </h2>
              <button className="btn btn-secondary ml-auto md:hidden" onClick={() => setStep('menu')}>
                Volver a la carta
              </button>
            </div>

            <div role="group" aria-label="Mesa" className="mt-3 flex flex-wrap">
              {tenant.tables.map((t) => (
                <button key={t} className="chip mb-2 mr-2" aria-pressed={table === t} onClick={() => setTable(t)}>
                  {t}
                  {openByTable.has(t) && <span className="ml-1.5 text-xs font-semibold">· cuenta abierta</span>}
                </button>
              ))}
            </div>

            {lines.length === 0 ? (
              <p className="mt-2 rounded-lg bg-cream p-3 text-muted">Toca un artículo de la carta para añadirlo al pedido.</p>
            ) : (
              <ul className="mt-2 divide-y divide-line">
                {lines.map((l) => (
                  <li key={l.itemId} className="flex items-center py-2">
                    <div className="min-w-0 flex-1">
                      <div className="font-semibold">{l.name}</div>
                      <div className="text-sm text-muted">
                        {eur(l.price * l.qty)} · {STATION_LABEL[l.station]}
                      </div>
                    </div>
                    <button className="btn btn-secondary min-w-touch px-0 text-xl" aria-label={`Quitar uno de ${l.name}`} onClick={() => change(l.itemId, -1)}>
                      −
                    </button>
                    <span className="num w-9 text-center text-2xl" aria-label={`${l.qty} unidades`}>
                      {l.qty}
                    </span>
                    <button className="btn btn-primary min-w-touch px-0 text-xl" aria-label={`Añadir uno de ${l.name}`} onClick={() => change(l.itemId, 1)}>
                      +
                    </button>
                  </li>
                ))}
              </ul>
            )}

            <label className="mt-3 block text-sm font-semibold" htmlFor="note">
              Nota (para cocina y barra)
            </label>
            <input id="note" className="field mt-1" value={note} onChange={(e) => setNote(e.target.value)} maxLength={200} placeholder="Sin sal, sin cebolla…" />

            <div className="mt-4 flex items-baseline border-t-2 border-khaki pt-3">
              <span className="text-lg font-bold">Total</span>
              <span className="num ml-auto text-4xl">{eur(total)}</span>
            </div>
            <button className="btn btn-primary mt-3 w-full text-lg" disabled={count === 0 || sending} onClick={() => void send()}>
              {sendLabel} · {table}
            </button>

            {account && (
              <div className="mt-5 rounded-lg bg-cream p-3" aria-labelledby="acc-title" role="region">
                <h3 id="acc-title" className="font-bold">
                  Cuenta de {table}: {eur(account.total)}
                </h3>
                <p className="text-sm text-muted">Ya pedido en rondas anteriores. No se cierra hasta que se cobre en caja.</p>
                <ul className="mt-2 text-sm">
                  {account.lines.map((l) => (
                    <li key={l.itemId} className="flex justify-between py-0.5">
                      <span>
                        {l.qty}× {l.name}
                      </span>
                      <span>{eur(l.qty * l.price)}</span>
                    </li>
                  ))}
                </ul>
                <ul className="mt-2 flex flex-wrap text-xs" aria-label="Estado de los tickets">
                  {account.orders.map((o) => (
                    <li key={o.id} className="mb-1 mr-3">
                      <span className="font-semibold">{STATION_LABEL[o.station]}</span> {STATUS_LABEL[o.status].toLowerCase()}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          {/* Carta */}
          <section aria-labelledby="menu-title" className={`${step === 'menu' ? 'block' : 'hidden'} md:block`}>
            <h2 id="menu-title" className="sr-only">
              Carta
            </h2>
            <div role="group" aria-label="Categoría" className="-mx-4 flex overflow-x-auto px-4 pb-2">
              {cats.map((c) => (
                <button key={c.id} className="chip mr-2 shrink-0" aria-pressed={cat === c.id} onClick={() => setCat(c.id)}>
                  {c.name}
                </button>
              ))}
            </div>
            <p className="mt-1 text-sm text-muted">
              Mesa seleccionada: <strong className="text-ink">{table}</strong>
            </p>

            {tenant.menu.filter((i) => i.category === cat).length === 0 ? (
              <p className="mt-4 rounded-lg bg-cream p-4 text-muted">No hay artículos disponibles en esta categoría.</p>
            ) : (
              <ul className="mt-3 grid grid-cols-2 gap-3 lg:grid-cols-3">
                {tenant.menu
                  .filter((i) => i.category === cat)
                  .map((i) => {
                    const qty = cart[i.id] ?? 0
                    return (
                      <li key={i.id}>
                        <button
                          onClick={() => change(i.id, 1)}
                          className={`relative flex min-h-[6rem] w-full flex-col justify-between rounded-xl border-2 p-3 text-left hover:bg-cream active:bg-straw ${qty ? 'border-brand bg-cream' : 'border-edge bg-paper'}`}
                        >
                          <span className="pr-8 text-base font-semibold leading-snug">{i.name}</span>
                          <span className="num mt-2 text-2xl">{eur(i.price)}</span>
                          {qty > 0 && <span className="sr-only">{`, ${qty} en el pedido`}</span>}
                          {qty > 0 && (
                            <span aria-hidden="true" className="num absolute right-2 top-2 min-w-[1.9rem] rounded-full bg-khaki px-2 py-1 text-center text-lg text-cream">
                              {qty}
                            </span>
                          )}
                        </button>
                      </li>
                    )
                  })}
              </ul>
            )}
          </section>

          {/* Resumen fijo solo en móvil */}
          {step === 'menu' && count > 0 && (
            <div className="fixed inset-x-0 z-20 px-4 md:hidden" style={{ bottom: 'calc(4.75rem + env(safe-area-inset-bottom))' }}>
              <button className="btn btn-primary w-full justify-between text-lg shadow-lg" onClick={() => setStep('cart')}>
                <span>Ver pedido · {count}</span>
                <span className="num text-2xl">{eur(total)}</span>
              </button>
            </div>
          )}
        </div>
      ) : toServe.length === 0 ? (
        <p className="mt-10 text-center text-muted">Todavía no hay nada listo. Los tickets aparecen aquí cuando cocina o barra los terminan.</p>
      ) : (
        <ul className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {toServe.map((o) => (
            <li key={o.id} className="panel p-4">
              <div className="flex items-baseline">
                <span className="num text-4xl text-ready">{o.number}</span>
                <span className="ml-3 text-xl font-bold">{o.table}</span>
                <span className="ml-auto rounded-full bg-cream px-2.5 py-1 text-xs font-bold">{STATION_LABEL[o.station]}</span>
              </div>
              <p className="mt-2 text-muted">{o.lines.map((l) => `${l.qty}× ${l.name}`).join(', ')}</p>
              <button className="btn btn-ready mt-3 w-full" onClick={() => safe(setStatus(tenant.id, o.number, 'delivered'))}>
                Marcar como entregado
              </button>
            </li>
          ))}
        </ul>
      )}
    </main>
  )
}
