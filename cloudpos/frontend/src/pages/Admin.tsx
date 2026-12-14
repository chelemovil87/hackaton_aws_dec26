import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { useOutletContext } from 'react-router-dom'
import { api } from '../lib/api'
import { day, clock, duration, eur } from '../lib/format'
import { useNow, useTitle } from '../lib/hooks'
import { ROLE_LABEL } from '../lib/roles'
import { notifyError } from '../lib/toast'
import { AREA_LABEL, STATION_LABEL, type AdminCategory, type AdminMenuItem, type Category, type Station, type Vat, VAT_RATES, type Role, type ShiftRecord, type StaffMember, type Tenant } from '../lib/types'

type Ctx = Tenant & { role: Role; reload: () => Promise<void> }
type Tab = 'menu' | 'categories' | 'tables' | 'staff' | 'shifts' | 'business'

const input = 'field'
const primary = 'btn btn-primary'
const ghost = 'btn btn-secondary text-sm'
const danger = 'btn btn-danger text-sm'

/** "9,50" o "9.5" → 950 céntimos; null si no es un importe válido. */
function toCents(text: string): number | null {
  const n = Number(text.trim().replace(',', '.'))
  return Number.isFinite(n) && n >= 0 && n <= 10_000 ? Math.round(n * 100) : null
}
const toEuros = (cents: number) => (cents / 100).toFixed(2).replace('.', ',')

const fail = (e: unknown) => notifyError(e instanceof Error ? e.message : 'Algo ha fallado')

export default function Admin() {
  const ctx = useOutletContext<Ctx>()
  const [tab, setTab] = useState<Tab>('menu')
  useTitle(`Administración · ${ctx.name}`)
  const tabs: [Tab, string][] = [
    ['menu', 'Carta'],
    ['categories', 'Categorías'],
    ['tables', 'Mesas'],
    ['staff', 'Equipo'],
    ['shifts', 'Fichajes'],
    ['business', 'Negocio'],
  ]
  return (
    <main id="main" tabIndex={-1} className="mx-auto w-full max-w-4xl flex-1 px-4 py-6">
      <h1 className="text-2xl font-bold">Administración</h1>
      <div className="mt-4 flex flex-wrap" role="group" aria-label="Secciones de administración">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            aria-pressed={tab === id}
            onClick={() => setTab(id)}
            className="chip mb-2 mr-2"
          >
            {label}
          </button>
        ))}
      </div>
      <div className="mt-6">
        {tab === 'menu' && <MenuAdmin ctx={ctx} />}
        {tab === 'categories' && <CategoriesAdmin ctx={ctx} />}
        {tab === 'tables' && <TablesAdmin ctx={ctx} />}
        {tab === 'staff' && <StaffAdmin ctx={ctx} />}
        {tab === 'shifts' && <ShiftsAdmin ctx={ctx} />}
        {tab === 'business' && <BusinessAdmin ctx={ctx} />}
      </div>
    </main>
  )
}

/* ---------------- Carta ---------------- */

function MenuAdmin({ ctx }: { ctx: Ctx }) {
  const base = `/api/t/${ctx.id}/admin/menu`
  const [items, setItems] = useState<AdminMenuItem[] | null>(null)
  const [name, setName] = useState('')
  const [price, setPrice] = useState('')
  const [categories, setCategories] = useState<AdminCategory[] | null>(null)
  const [category, setCategory] = useState<Category>('')
  const [station, setStation] = useState<'' | Station>('')
  const [vat, setVat] = useState<Vat>(10)

  const load = useCallback(() => api<AdminMenuItem[]>(base).then(setItems).catch(fail), [base])
  useEffect(() => void load(), [load])
  useEffect(() => {
    api<AdminCategory[]>(`/api/t/${ctx.id}/admin/categories`).then(setCategories).catch(fail)
  }, [ctx.id])

  const refresh = async () => {
    await load()
    await ctx.reload()
  }

  const add = async (e: FormEvent) => {
    e.preventDefault()
    const cents = toCents(price)
    if (cents === null) return notifyError('Escribe un precio válido, por ejemplo 9,50')
    try {
      await api(base, { method: 'POST', body: { name, price: cents, category: catId, station: station || undefined, vat } })
      setName('')
      setPrice('')
      await refresh()
    } catch (err) {
      fail(err)
    }
  }

  if (!items || !categories) return <p className="text-muted">Cargando carta…</p>
  if (categories.length === 0) return <p className="rounded-2xl bg-cream p-4">Para añadir artículos necesitas al menos una categoría. Créala en la pestaña «Categorías».</p>
  const catId = categories.some((c) => c.id === category) ? category : categories[0].id

  return (
    <div>
      <form onSubmit={add} className="flex flex-wrap items-end gap-3 rounded-2xl border border-line bg-paper p-4">
        <label className="min-w-48 flex-1 text-sm font-semibold">
          Artículo nuevo
          <input className={`${input} mt-1 w-full font-normal`} value={name} onChange={(e) => setName(e.target.value)} required maxLength={80} placeholder="Tostada con tomate" />
        </label>
        <label className="w-28 text-sm font-semibold">
          Precio (€)
          <input className={`${input} mt-1 w-full font-normal`} value={price} onChange={(e) => setPrice(e.target.value)} required inputMode="decimal" placeholder="3,50" />
        </label>
        <label className="text-sm font-semibold">
          Categoría
          <select className={`${input} mt-1 block font-normal`} value={catId} onChange={(e) => setCategory(e.target.value)}>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm font-semibold">
          Se prepara en
          <select className={`${input} mt-1 block font-normal`} value={station} onChange={(e) => setStation(e.target.value as '' | Station)}>
            <option value="">Automático (bebidas en barra)</option>
            <option value="kitchen">{STATION_LABEL.kitchen}</option>
            <option value="bar">{STATION_LABEL.bar}</option>
          </select>
        </label>
        <label className="text-sm font-semibold">
          IVA
          <select className={`${input} mt-1 block font-normal`} value={vat} onChange={(e) => setVat(Number(e.target.value) as Vat)}>
            {VAT_RATES.map((v) => (
              <option key={v} value={v}>
                {v} %
              </option>
            ))}
          </select>
        </label>
        <button className={primary}>Añadir a la carta</button>
      </form>
      <VatHelp />

      {items.length === 0 && <p className="mt-6 text-muted">La carta está vacía. Añade tu primer artículo.</p>}
      {categories.map((c) => {
        const group = items.filter((i) => i.category === c.id)
        if (!group.length) return null
        return (
          <section key={c.id} className="mt-8">
            <h2 className="text-lg font-bold">{c.name}</h2>
            <ul className="mt-2 divide-y divide-line rounded-2xl border border-line bg-paper">
              {group.map((i) => (
                <MenuRow key={`${i.id}:${i.name}:${i.price}:${i.category}:${i.station}:${i.vat}:${i.active}`} item={i} categories={categories} base={base} onChange={refresh} />
              ))}
            </ul>
          </section>
        )
      })}
    </div>
  )
}

function MenuRow({ item, categories, base, onChange }: { item: AdminMenuItem; categories: AdminCategory[]; base: string; onChange: () => Promise<void> }) {
  const [name, setName] = useState(item.name)
  const [price, setPrice] = useState(toEuros(item.price))
  const [category, setCategory] = useState(item.category)
  const [station, setStation] = useState<Station>(item.station)
  const [vat, setVat] = useState<Vat>(item.vat)
  const dirty = name.trim() !== item.name || toCents(price) !== item.price || category !== item.category || station !== item.station || vat !== item.vat

  const patch = async (body: object) => {
    try {
      await api(`${base}/${item.id}`, { method: 'PATCH', body })
      await onChange()
    } catch (e) {
      fail(e)
    }
  }
  const save = () => {
    const cents = toCents(price)
    if (cents === null) return notifyError('Escribe un precio válido, por ejemplo 9,50')
    if (!name.trim()) return notifyError('El artículo necesita un nombre')
    void patch({ name, price: cents, category, station, vat })
  }
  const remove = async () => {
    if (!confirm(`¿Eliminar «${item.name}» de la carta? Los pedidos anteriores no se modifican.`)) return
    try {
      await api(`${base}/${item.id}`, { method: 'DELETE' })
      await onChange()
    } catch (e) {
      fail(e)
    }
  }

  return (
    <li className={`flex flex-wrap items-center gap-2 p-3 ${item.active ? '' : 'bg-cream'}`}>
      <input aria-label="Nombre" className={`${input} min-w-40 flex-1`} value={name} onChange={(e) => setName(e.target.value)} maxLength={80} />
      <input aria-label="Precio en euros" className={`${input} w-24`} value={price} onChange={(e) => setPrice(e.target.value)} inputMode="decimal" />
      <select aria-label="Categoría" className={input} value={category} onChange={(e) => setCategory(e.target.value)}>
        {categories.map((c) => (
          <option key={c.id} value={c.id}>
            {c.name}
          </option>
        ))}
      </select>
      <select aria-label="Se prepara en" className={input} value={station} onChange={(e) => setStation(e.target.value as Station)}>
        <option value="kitchen">{STATION_LABEL.kitchen}</option>
        <option value="bar">{STATION_LABEL.bar}</option>
      </select>
      <select aria-label="IVA" className={input} value={vat} onChange={(e) => setVat(Number(e.target.value) as Vat)}>
        {VAT_RATES.map((v) => (
          <option key={v} value={v}>
            IVA {v} %
          </option>
        ))}
      </select>
      <label className="flex items-center gap-1.5 text-sm font-semibold">
        <input type="checkbox" checked={item.active} onChange={(e) => void patch({ active: e.target.checked })} className="h-5 w-5" />
        Disponible
      </label>
      <button onClick={save} disabled={!dirty} className={ghost}>
        Guardar
      </button>
      <button onClick={() => void remove()} className={danger} aria-label={`Eliminar ${item.name}`}>
        Eliminar
      </button>
    </li>
  )
}

/* ---------------- Categorías ---------------- */

function CategoriesAdmin({ ctx }: { ctx: Ctx }) {
  const base = `/api/t/${ctx.id}/admin/categories`
  const [cats, setCats] = useState<AdminCategory[] | null>(null)
  const [name, setName] = useState('')
  const [station, setStation] = useState<Station>('kitchen')

  const load = useCallback(() => api<AdminCategory[]>(base).then(setCats).catch(fail), [base])
  useEffect(() => void load(), [load])
  const refresh = async () => {
    await load()
    await ctx.reload()
  }

  const add = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await api(base, { method: 'POST', body: { name, station } })
      setName('')
      await refresh()
    } catch (err) {
      fail(err)
    }
  }
  const move = async (i: number, dir: -1 | 1) => {
    if (!cats) return
    const ids = cats.map((c) => c.id)
    ;[ids[i], ids[i + dir]] = [ids[i + dir], ids[i]]
    try {
      setCats(await api<AdminCategory[]>(`${base}/order`, { method: 'PUT', body: { ids } }))
      await ctx.reload()
    } catch (err) {
      fail(err)
    }
  }

  if (!cats) return <p className="text-muted">Cargando categorías…</p>
  return (
    <div>
      <p className="mb-4 text-muted">
        Las categorías agrupan la carta en las pantallas de comandas y en los informes. Crea las que necesite tu local (tapas, cafés, cócteles, menús…) y ordénalas como quieras.
        La pantalla indicada es donde se preparan por defecto los artículos nuevos de cada categoría.
      </p>
      <form onSubmit={add} className="flex flex-wrap items-end gap-3 rounded-2xl border border-line bg-paper p-4">
        <label className="min-w-48 flex-1 text-sm font-semibold">
          Categoría nueva
          <input className={`${input} mt-1 w-full font-normal`} value={name} onChange={(e) => setName(e.target.value)} required maxLength={40} placeholder="Tapas" />
        </label>
        <label className="text-sm font-semibold">
          Se prepara en
          <select className={`${input} mt-1 block font-normal`} value={station} onChange={(e) => setStation(e.target.value as Station)}>
            <option value="kitchen">{STATION_LABEL.kitchen}</option>
            <option value="bar">{STATION_LABEL.bar}</option>
          </select>
        </label>
        <button className={primary}>Añadir categoría</button>
      </form>

      {cats.length === 0 && <p className="mt-6 text-muted">No hay categorías. Añade la primera para poder crear artículos.</p>}
      <ul className="mt-6 divide-y divide-line rounded-2xl border border-line bg-paper">
        {cats.map((c, i) => (
          <CategoryRow key={`${c.id}:${c.name}:${c.station}:${c.items}`} cat={c} first={i === 0} last={i === cats.length - 1} base={base} onChange={refresh} onMove={(d) => void move(i, d)} />
        ))}
      </ul>
    </div>
  )
}

function CategoryRow({ cat, first, last, base, onChange, onMove }: { cat: AdminCategory; first: boolean; last: boolean; base: string; onChange: () => Promise<void>; onMove: (dir: -1 | 1) => void }) {
  const [name, setName] = useState(cat.name)
  const [station, setStation] = useState<Station>(cat.station)
  const dirty = name.trim() !== cat.name || station !== cat.station
  const save = async () => {
    if (!name.trim()) return notifyError('La categoría necesita un nombre')
    try {
      await api(`${base}/${cat.id}`, { method: 'PATCH', body: { name, station } })
      await onChange()
    } catch (e) {
      fail(e)
    }
  }
  const remove = async () => {
    if (!confirm(`¿Eliminar la categoría «${cat.name}»?`)) return
    try {
      await api(`${base}/${cat.id}`, { method: 'DELETE' })
      await onChange()
    } catch (e) {
      fail(e)
    }
  }
  return (
    <li className="flex flex-wrap items-center gap-2 p-3">
      <div className="flex">
        <button className={`${ghost} mr-1`} disabled={first} onClick={() => onMove(-1)} aria-label={`Subir ${cat.name}`}>
          ▲
        </button>
        <button className={ghost} disabled={last} onClick={() => onMove(1)} aria-label={`Bajar ${cat.name}`}>
          ▼
        </button>
      </div>
      <input aria-label="Nombre de la categoría" className={`${input} min-w-40 flex-1`} value={name} onChange={(e) => setName(e.target.value)} maxLength={40} />
      <select aria-label="Se prepara en" className={input} value={station} onChange={(e) => setStation(e.target.value as Station)}>
        <option value="kitchen">{STATION_LABEL.kitchen}</option>
        <option value="bar">{STATION_LABEL.bar}</option>
      </select>
      <span className="w-28 text-sm text-muted">
        {cat.items} artículo{cat.items === 1 ? '' : 's'}
      </span>
      <button onClick={() => void save()} disabled={!dirty} className={ghost}>
        Guardar
      </button>
      <button onClick={() => void remove()} disabled={cat.items > 0} className={danger} aria-label={`Eliminar ${cat.name}`} title={cat.items > 0 ? 'Mueve o elimina sus artículos para poder borrarla' : undefined}>
        Eliminar
      </button>
    </li>
  )
}

const VAT_GUIDE: [string, Vat][] = [
  ['Comida y bebida servidas en el local (incluido alcohol)', 10],
  ['Menú del día con bebida', 10],
  ['Comida preparada para llevar o a domicilio', 10],
  ['Agua, zumos, café o infusiones para llevar', 10],
  ['Refrescos con azúcar o edulcorantes para llevar (latas, botellas)', 21],
  ['Bebidas alcohólicas vendidas para llevar, sin servicio', 21],
  ['Catering de eventos con servicio de comida', 10],
  ['Alquiler de salón sin servicio de comida', 21],
  ['Alojamiento hotelero', 10],
  ['Entrada a discoteca o sala de fiestas', 21],
  ['Comisiones de plataformas de reparto', 21],
]

function VatHelp() {
  return (
    <details className="mt-3 rounded-2xl border border-line bg-paper p-4">
      <summary className="cursor-pointer text-sm font-semibold">¿Qué IVA aplicar? (guía para España)</summary>
      <p className="mt-2 text-sm text-muted">
        Los precios de la carta ya llevan el IVA incluido. Elige el tipo de cada artículo; las ventas pasadas conservan el que tenían al venderse. Es orientativo: confírmalo con tu gestoría.
      </p>
      <table className="mt-2 w-full text-sm">
        <caption className="sr-only">Tipos de IVA según el tipo de operación</caption>
        <thead>
          <tr className="border-b border-line text-left">
            <th scope="col" className="py-1.5 pr-2">Operación</th>
            <th scope="col" className="py-1.5 text-right">IVA</th>
          </tr>
        </thead>
        <tbody>
          {VAT_GUIDE.map(([op, v]) => (
            <tr key={op} className="border-b border-line last:border-0">
              <th scope="row" className="py-1.5 pr-2 font-normal">{op}</th>
              <td className="num py-1.5 text-right">{v} %</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  )
}

/* ---------------- Mesas ---------------- */

function TablesAdmin({ ctx }: { ctx: Ctx }) {
  const base = `/api/t/${ctx.id}/admin/tables`
  const [tables, setTables] = useState<{ id: number; name: string }[] | null>(null)
  const [name, setName] = useState('')

  const load = useCallback(() => api<{ id: number; name: string }[]>(base).then(setTables).catch(fail), [base])
  useEffect(() => void load(), [load])

  const add = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await api(base, { method: 'POST', body: { name } })
      setName('')
      await load()
      await ctx.reload()
    } catch (err) {
      fail(err)
    }
  }
  const remove = async (id: number, label: string) => {
    if (!confirm(`¿Eliminar «${label}»?`)) return
    try {
      await api(`${base}/${id}`, { method: 'DELETE' })
      await load()
      await ctx.reload()
    } catch (err) {
      fail(err)
    }
  }

  if (!tables) return <p className="text-muted">Cargando mesas…</p>
  return (
    <div>
      <form onSubmit={add} className="flex flex-wrap items-end gap-3 rounded-2xl border border-line bg-paper p-4">
        <label className="min-w-48 flex-1 text-sm font-semibold">
          Mesa o zona nueva
          <input className={`${input} mt-1 w-full font-normal`} value={name} onChange={(e) => setName(e.target.value)} required maxLength={40} placeholder="Terraza 3" />
        </label>
        <button className={primary}>Añadir mesa</button>
      </form>
      {tables.length === 0 && <p className="mt-6 text-muted">No hay mesas. Sin mesas no se pueden tomar pedidos.</p>}
      <ul className="mt-6 divide-y divide-line rounded-2xl border border-line bg-paper">
        {tables.map((t) => (
          <li key={t.id} className="flex items-center gap-3 p-3">
            <span className="flex-1 font-semibold">{t.name}</span>
            <button onClick={() => void remove(t.id, t.name)} className={danger} aria-label={`Eliminar ${t.name}`}>
              Eliminar
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

/* ---------------- Equipo ---------------- */

const canManage = (actor: Role, target: Role) => target !== 'owner' && (actor === 'owner' || target !== 'admin')

function StaffAdmin({ ctx }: { ctx: Ctx }) {
  const base = `/api/t/${ctx.id}/admin/staff`
  const [staff, setStaff] = useState<StaffMember[] | null>(null)
  const [form, setForm] = useState({ name: '', email: '', password: '', role: 'waiter' as Role })
  const roles = (['admin', 'waiter', 'kitchen', 'cashier'] as Role[]).filter((r) => canManage(ctx.role, r))

  const load = useCallback(() => api<StaffMember[]>(base).then(setStaff).catch(fail), [base])
  useEffect(() => void load(), [load])

  const add = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await api(base, { method: 'POST', body: form })
      setForm({ name: '', email: '', password: '', role: form.role })
      await load()
    } catch (err) {
      fail(err)
    }
  }
  const changeRole = async (m: StaffMember, role: Role) => {
    try {
      await api(`${base}/${m.id}`, { method: 'PATCH', body: { role } })
    } catch (err) {
      fail(err)
    }
    await load()
  }
  const remove = async (m: StaffMember) => {
    if (!confirm(`¿Quitar el acceso a ${m.name}? Su cuenta dejará de funcionar.`)) return
    try {
      await api(`${base}/${m.id}`, { method: 'DELETE' })
      await load()
    } catch (err) {
      fail(err)
    }
  }

  if (!staff) return <p className="text-muted">Cargando equipo…</p>
  return (
    <div>
      <form onSubmit={add} className="grid gap-3 rounded-2xl border border-line bg-paper p-4 sm:grid-cols-2">
        <label className="text-sm font-semibold">
          Nombre
          <input className={`${input} mt-1 w-full font-normal`} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required maxLength={60} />
        </label>
        <label className="text-sm font-semibold">
          Correo electrónico
          <input className={`${input} mt-1 w-full font-normal`} type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        </label>
        <label className="text-sm font-semibold">
          Contraseña inicial
          <input className={`${input} mt-1 w-full font-normal`} type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required minLength={8} autoComplete="new-password" />
        </label>
        <label className="text-sm font-semibold">
          Rol
          <select className={`${input} mt-1 block w-full font-normal`} value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
            {roles.map((r) => (
              <option key={r} value={r}>
                {ROLE_LABEL[r]}
              </option>
            ))}
          </select>
        </label>
        <div className="sm:col-span-2">
          <button className={primary}>Crear cuenta</button>
          <span className="ml-3 text-sm text-muted">Comparte la contraseña con la persona en mano; mínimo 8 caracteres.</span>
        </div>
      </form>

      <ul className="mt-6 divide-y divide-line rounded-2xl border border-line bg-paper">
        {staff.map((m) => {
          const editable = canManage(ctx.role, m.role)
          return (
            <li key={m.id} className="flex flex-wrap items-center gap-3 p-3">
              <div className="min-w-48 flex-1">
                <div className="font-semibold">{m.name}</div>
                <div className="text-sm text-muted">{m.email}</div>
              </div>
              {editable ? (
                <>
                  <select aria-label={`Rol de ${m.name}`} className={input} value={m.role} onChange={(e) => void changeRole(m, e.target.value as Role)}>
                    {roles.map((r) => (
                      <option key={r} value={r}>
                        {ROLE_LABEL[r]}
                      </option>
                    ))}
                  </select>
                  <button onClick={() => void remove(m)} className={danger}>
                    Quitar acceso
                  </button>
                </>
              ) : (
                <span className="text-sm font-semibold text-muted">{ROLE_LABEL[m.role]}</span>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

/* ---------------- Fichajes ---------------- */

function ShiftsAdmin({ ctx }: { ctx: Ctx }) {
  const [days, setDays] = useState(7)
  const [shifts, setShifts] = useState<ShiftRecord[] | null>(null)
  const now = useNow(60_000)

  useEffect(() => {
    setShifts(null)
    api<ShiftRecord[]>(`/api/t/${ctx.id}/admin/attendance?days=${days}`).then(setShifts).catch(fail)
  }, [ctx.id, days])

  if (!shifts) return <p className="text-muted">Cargando fichajes…</p>

  const length = (s: ShiftRecord) => (s.endedAt ?? now) - s.startedAt
  // El descanso no cuenta como tiempo trabajado
  const totals = new Map<string, number>()
  for (const s of shifts) if (s.area !== 'break') totals.set(s.name, (totals.get(s.name) ?? 0) + length(s))

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3">
        <label className="text-sm font-semibold">
          Periodo{' '}
          <select className={input} value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={1}>Últimas 24 horas</option>
            <option value={7}>Últimos 7 días</option>
            <option value={14}>Últimos 14 días</option>
            <option value={30}>Últimos 30 días</option>
          </select>
        </label>
        <span className="text-sm text-muted">Las horas no incluyen los descansos.</span>
      </div>

      {shifts.length === 0 ? (
        <p className="mt-6 text-muted">No hay fichajes en este periodo.</p>
      ) : (
        <>
          <h2 className="mt-6 text-lg font-bold">Horas por persona</h2>
          <ul className="mt-2 divide-y divide-line rounded-2xl border border-line bg-paper">
            {[...totals.entries()]
              .sort((a, b) => b[1] - a[1])
              .map(([name, ms]) => (
                <li key={name} className="flex justify-between p-3">
                  <span className="font-semibold">{name}</span>
                  <span className="num text-xl">{duration(ms)}</span>
                </li>
              ))}
          </ul>

          <h2 className="mt-8 text-lg font-bold">Detalle</h2>
          <div className="mt-2 overflow-x-auto rounded-2xl border border-line bg-paper">
            <table className="w-full min-w-[32rem] text-left text-sm">
              <thead className="border-b border-line text-muted">
                <tr>
                  <th className="p-3 font-semibold">Día</th>
                  <th className="p-3 font-semibold">Persona</th>
                  <th className="p-3 font-semibold">Zona</th>
                  <th className="p-3 font-semibold">Horario</th>
                  <th className="p-3 font-semibold">Duración</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {shifts.map((s) => (
                  <tr key={s.id}>
                    <td className="p-3">{day(s.startedAt)}</td>
                    <td className="p-3 font-semibold">{s.name}</td>
                    <td className="p-3">{AREA_LABEL[s.area]}</td>
                    <td className="p-3">
                      {clock(s.startedAt)} – {s.endedAt ? clock(s.endedAt) : <span className="font-semibold text-ready">en curso</span>}
                    </td>
                    <td className="p-3">{duration(length(s))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

/* ---------------- Negocio ---------------- */

function BusinessAdmin({ ctx }: { ctx: Ctx }) {
  const [name, setName] = useState(ctx.name)
  const [saved, setSaved] = useState(false)
  const save = async (e: FormEvent) => {
    e.preventDefault()
    try {
      await api(`/api/t/${ctx.id}/admin/settings`, { method: 'PATCH', body: { name } })
      await ctx.reload()
      setSaved(true)
    } catch (err) {
      fail(err)
    }
  }
  return (
    <form onSubmit={save} className="max-w-md rounded-2xl border border-line bg-paper p-4">
      <label className="block text-sm font-semibold">
        Nombre del negocio
        <input
          className={`${input} mt-1 w-full font-normal`}
          value={name}
          onChange={(e) => {
            setName(e.target.value)
            setSaved(false)
          }}
          required
          minLength={2}
          maxLength={60}
        />
      </label>
      <div className="mt-3 flex items-center gap-3">
        <button className={primary} disabled={name.trim() === ctx.name}>
          Guardar nombre
        </button>
        {saved && <span className="text-sm font-semibold text-ready">Guardado</span>}
      </div>
      <p className="mt-4 text-sm text-muted">
        Precios de ejemplo: {eur(950)}. Los importes se guardan en céntimos y siempre se calculan en el servidor.
      </p>
    </form>
  )
}
