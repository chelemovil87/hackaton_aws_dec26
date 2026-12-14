import { useCallback, useEffect, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api } from '../lib/api'
import { clock, duration } from '../lib/format'
import { useNow, useTitle } from '../lib/hooks'
import { ROLE_LABEL } from '../lib/roles'
import { notifyError } from '../lib/toast'
import { useAuth } from '../lib/auth'
import { AREA_LABEL, type Area, type Presence, type Role, type Tenant } from '../lib/types'

type Ctx = Tenant & { role: Role }
type Where = Area | 'out'

const MINE: Area[] = ['floor', 'kitchen', 'bar', 'cashier', 'break']
const COLUMNS: Where[] = ['floor', 'kitchen', 'bar', 'cashier', 'break', 'out']
const DOT: Record<Where, string> = {
  floor: 'bg-brand',
  kitchen: 'bg-warn',
  bar: 'bg-late',
  cashier: 'bg-khaki',
  break: 'bg-olive',
  out: 'bg-sage',
}

export default function Team() {
  const ctx = useOutletContext<Ctx>()
  const { user } = useAuth()
  const base = `/api/t/${ctx.id}`
  const isAdmin = ctx.role === 'owner' || ctx.role === 'admin'
  const [people, setPeople] = useState<Presence[] | null>(null)
  const [busy, setBusy] = useState(false)
  const now = useNow(30_000)
  useTitle(`Equipo · ${ctx.name}`)

  const load = useCallback(() => api<Presence[]>(`${base}/presence`).then(setPeople).catch((e: Error) => notifyError(e.message)), [base])
  useEffect(() => {
    void load()
    const id = setInterval(() => void load(), 10_000) // el tablero se refresca solo
    return () => clearInterval(id)
  }, [load])

  const move = async (userId: number | null, area: Where) => {
    setBusy(true)
    try {
      const url = userId === null ? `${base}/presence/me` : `${base}/admin/presence/${userId}`
      setPeople(await api<Presence[]>(url, { method: 'POST', body: { area } }))
    } catch (e) {
      notifyError(e instanceof Error ? e.message : 'No se pudo cambiar')
    } finally {
      setBusy(false)
    }
  }

  if (!people) return <p className="p-8 text-muted">Cargando equipo…</p>
  const mine = people.find((p) => p.userId === user?.id)
  const present = people.filter((p) => p.area).length

  return (
    <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
      <h1 className="text-2xl font-bold">Equipo</h1>
      <p className="text-muted">
        {present === 0 ? 'Ahora mismo no hay nadie fichado.' : `${present} ${present === 1 ? 'persona' : 'personas'} trabajando ahora.`}
      </p>

      <section aria-labelledby="mine" className="panel mt-6 p-4">
        <h2 id="mine" className="font-bold">
          Mi fichaje · <span className="font-semibold text-muted">{mine?.area ? `en ${AREA_LABEL[mine.area]} desde las ${clock(mine.since!)}` : 'fuera'}</span>
        </h2>
        <div className="mt-3 flex flex-wrap">
          {MINE.map((a) => (
            <button
              key={a}
              disabled={busy}
              aria-pressed={mine?.area === a}
              onClick={() => void move(null, a)}
              className="chip mb-2 mr-2"
            >
              {a === 'break' ? 'Descanso' : `Estoy en ${AREA_LABEL[a].toLowerCase()}`}
            </button>
          ))}
          <button
            disabled={busy || !mine?.area}
            onClick={() => void move(null, 'out')}
            className="btn btn-danger mb-2"
          >
            Terminar jornada
          </button>
        </div>
      </section>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        {COLUMNS.map((col) => {
          const here = people.filter((p) => (p.area ?? 'out') === col)
          return (
            <section key={col} aria-labelledby={`col-${col}`} className={`rounded-xl border border-line p-3 ${col === 'out' ? 'bg-cream' : 'bg-paper'}`}>
              <h2 id={`col-${col}`} className="flex items-center gap-2 font-bold">
                <span className={`h-3 w-3 rounded-full ${DOT[col]}`} aria-hidden />
                {AREA_LABEL[col]} <span className="font-semibold text-muted">{here.length}</span>
              </h2>
              {here.length === 0 ? (
                <p className="mt-3 text-sm text-muted">Nadie</p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {here.map((p) => (
                    <li key={p.userId} className="rounded-lg bg-page p-2.5">
                      <div className="font-semibold">{p.name}</div>
                      <div className="text-sm text-muted">
                        {ROLE_LABEL[p.role]}
                        {p.since && ` · desde ${clock(p.since)} (${duration(now - p.since)})`}
                      </div>
                      {isAdmin && (
                        <select
                          aria-label={`Mover a ${p.name}`}
                          className="field mt-2 text-sm"
                          value={p.area ?? 'out'}
                          disabled={busy}
                          onChange={(e) => void move(p.userId, e.target.value as Where)}
                        >
                          {COLUMNS.map((c) => (
                            <option key={c} value={c}>
                              {AREA_LABEL[c]}
                            </option>
                          ))}
                        </select>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          )
        })}
      </div>
    </main>
  )
}
