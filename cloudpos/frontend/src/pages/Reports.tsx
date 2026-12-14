import { useCallback, useEffect, useMemo, useState } from 'react'
import { useOutletContext } from 'react-router-dom'
import { BarChart, DataTable, Delta, HBars, Kpi, Section } from '../components/charts'
import { eur } from '../lib/format'
import { useTitle } from '../lib/hooks'
import {
  downloadSalesCsv,
  fetchReport,
  longDay,
  minutes,
  pct,
  PRESET_LABEL,
  presetRange,
  shortDay,
  WEEKDAY,
  type Preset,
  type Report,
} from '../lib/reports'
import { notifyError } from '../lib/toast'
import { AREA_LABEL, STATION_LABEL, type Area, type Tenant } from '../lib/types'

const PRESETS = Object.keys(PRESET_LABEL) as Preset[]
const num = (n: number) => n.toLocaleString('es-ES')

export default function Reports() {
  const tenant = useOutletContext<Tenant>()
  useTitle(`Informes · ${tenant.name}`)
  const [preset, setPreset] = useState<Preset | 'custom'>('7d')
  const [range, setRange] = useState(() => presetRange('7d'))
  const [report, setReport] = useState<Report | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = useCallback(() => {
    setLoading(true)
    setError('')
    fetchReport(tenant.id, range.from, range.to)
      .then(setReport)
      .catch((e) => setError(e instanceof Error ? e.message : 'No se pudo cargar el informe'))
      .finally(() => setLoading(false))
  }, [tenant.id, range.from, range.to])
  useEffect(load, [load])

  const choose = (p: Preset) => {
    setPreset(p)
    setRange(presetRange(p))
  }
  const custom = (key: 'from' | 'to', value: string) => {
    if (!value) return
    const next = { ...range, [key]: value }
    if (next.from > next.to) return notifyError('La fecha inicial no puede ser posterior a la final')
    setPreset('custom')
    setRange(next)
  }

  const insights = useMemo(() => (report ? buildInsights(report) : []), [report])
  const unsold = useMemo(() => {
    if (!report) return []
    const sold = new Set(report.items.map((i) => i.itemId))
    return tenant.menu.filter((m) => !sold.has(m.id))
  }, [report, tenant.menu])

  return (
    <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
      <div className="flex flex-wrap items-end print:hidden">
        <div className="mr-auto">
          <h1 className="text-3xl font-bold">Informes</h1>
          <p className="text-muted">Ventas, equipo, cocina y mesas. Solo cuentas ya cobradas.</p>
        </div>
      </div>

      <div className="mt-4 panel p-4 print:hidden">
        <div role="group" aria-label="Periodo" className="flex flex-wrap">
          {PRESETS.map((p) => (
            <button key={p} className="chip mb-2 mr-2" aria-pressed={preset === p} onClick={() => choose(p)}>
              {PRESET_LABEL[p]}
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-end">
          <label className="mr-3 text-sm font-semibold">
            Desde
            <input type="date" className="field mt-1 block" value={range.from} max={range.to} onChange={(e) => custom('from', e.target.value)} />
          </label>
          <label className="mr-3 text-sm font-semibold">
            Hasta
            <input type="date" className="field mt-1 block" value={range.to} min={range.from} onChange={(e) => custom('to', e.target.value)} />
          </label>
          <button className="btn btn-primary mr-2 mt-3" onClick={() => void downloadSalesCsv(tenant.id, range.from, range.to).catch((e) => notifyError(e instanceof Error ? e.message : 'No se pudo descargar'))}>
            Descargar ventas (CSV)
          </button>
          <button className="btn btn-secondary mt-3" onClick={() => window.print()}>
            Imprimir
          </button>
        </div>
      </div>

      {error && (
        <p role="alert" className="mt-4 rounded-xl bg-late p-3 font-semibold text-paper">
          {error}{' '}
          <button className="underline" onClick={load}>
            Reintentar
          </button>
        </p>
      )}
      {loading && !report && <p className="mt-8 text-muted">Calculando informe…</p>}

      {report && (
        <div aria-busy={loading} className={loading ? 'opacity-60' : ''}>
          <p className="mt-4 text-muted" role="status">
            Periodo: {shortDay(report.range.from)} – {shortDay(report.range.to)} ({report.range.days} {report.range.days === 1 ? 'día' : 'días'}). Se compara con los {report.range.days} {report.range.days === 1 ? 'día' : 'días'} anteriores.
          </p>

          {report.totals.accounts === 0 ? (
            <p className="mt-6 rounded-lg bg-cream p-6 text-lg">
              No hay cuentas cobradas en este periodo. Prueba con otro rango o cobra alguna cuenta en caja.
            </p>
          ) : (
            <>
              <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                <Kpi label="Ventas" value={eur(report.totals.revenue)}>
                  <Delta now={report.totals.revenue} before={report.previous.revenue} />
                </Kpi>
                <Kpi label="Cuentas cobradas" value={num(report.totals.accounts)}>
                  <Delta now={report.totals.accounts} before={report.previous.accounts} />
                </Kpi>
                <Kpi label="Ticket medio por cuenta" value={eur(report.totals.avgTicket)}>
                  <Delta now={report.totals.avgTicket} before={report.previous.avgTicket} />
                </Kpi>
                <Kpi label="Artículos vendidos" value={num(report.totals.items)}>
                  <Delta now={report.totals.items} before={report.previous.items} />
                </Kpi>
                <Kpi label="Tiempo medio en mesa" value={minutes(report.totals.avgStayMin)}>
                  <span className="text-sm text-muted">Desde que se abre la cuenta hasta que se cobra</span>
                </Kpi>
                <Kpi label="Pendiente de cobro ahora" value={eur(report.totals.pending)}>
                  <span className="text-sm text-muted">Cuentas abiertas en este momento</span>
                </Kpi>
              </div>

              {insights.length > 0 && (
                <section aria-labelledby="insights" className="mt-6 rounded-xl bg-khaki p-5 text-cream">
                  <h2 id="insights" className="text-xl font-bold text-paper">
                    Lo más destacado
                  </h2>
                  <ul className="mt-2 list-disc pl-5">
                    {insights.map((t, i) => (
                      <li key={i} className="py-0.5">
                        {t}
                      </li>
                    ))}
                  </ul>
                </section>
              )}

              <Section id="ventas" title="Ventas" hint="Cuándo se vende: por día, por hora a la que se pide y por día de la semana.">
                {report.range.days > 1 && (
                  <div className="panel min-w-0 p-4">
                    <h3 className="font-bold">Ventas por día</h3>
                    <BarChart
                      title="Ventas por día"
                      unit="Ventas"
                      format={eur}
                      data={report.byDay.map((d) => ({ label: longDay(d.day), tick: shortDay(d.day), value: d.revenue }))}
                    />
                  </div>
                )}
                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  <div className="panel min-w-0 p-4">
                    <h3 className="font-bold">Ventas por hora del pedido</h3>
                    <p className="text-sm text-muted">Para decidir turnos y refuerzos.</p>
                    <BarChart
                      title="Ventas por hora del pedido"
                      unit="Ventas"
                      format={eur}
                      data={report.byHour.map((h) => ({ label: `${String(h.hour).padStart(2, '0')}:00`, tick: String(h.hour), value: h.revenue }))}
                    />
                  </div>
                  <div className="panel min-w-0 p-4">
                    <h3 className="font-bold">Ventas por día de la semana</h3>
                    <p className="text-sm text-muted">Suma de todo el periodo.</p>
                    <BarChart
                      title="Ventas por día de la semana"
                      unit="Ventas"
                      format={eur}
                      data={report.byWeekday.map((d) => ({ label: WEEKDAY[d.dow], tick: WEEKDAY[d.dow].slice(0, 3), value: d.revenue }))}
                    />
                  </div>
                </div>
                <div className="panel mt-4 p-4">
                  <h3 className="font-bold">Cómo se ha cobrado</h3>
                  <HBars
                    format={eur}
                    rows={[
                      { label: 'Tarjeta', value: report.totals.card, note: `${pct(report.totals.card / report.totals.revenue)} de las ventas` },
                      { label: 'Efectivo', value: report.totals.cash, note: `${pct(report.totals.cash / report.totals.revenue)} de las ventas` },
                    ]}
                  />
                </div>
              </Section>

              <Section id="productos" title="Productos" hint="Qué se vende más, qué deja más dinero y qué no se mueve.">
                <div className="grid gap-4 lg:grid-cols-2">
                  <div className="panel min-w-0 p-4">
                    <h3 className="font-bold">Los que más facturan</h3>
                    <HBars format={eur} rows={report.items.slice(0, 8).map((i) => ({ label: i.name, value: i.revenue, note: `${num(i.qty)} uds · ${STATION_LABEL[i.station]}` }))} />
                  </div>
                  <div className="panel min-w-0 p-4">
                    <h3 className="font-bold">Los más pedidos (unidades)</h3>
                    <HBars
                      format={(v) => `${num(v)} uds`}
                      rows={[...report.items].sort((a, b) => b.qty - a.qty).slice(0, 8).map((i) => ({ label: i.name, value: i.qty, note: eur(i.revenue) }))}
                    />
                  </div>
                  <div className="panel min-w-0 p-4">
                    <h3 className="font-bold">Por categoría</h3>
                    <HBars format={eur} rows={report.categories.map((c) => ({ label: c.name, value: c.revenue, note: `${num(c.qty)} uds` }))} />
                  </div>
                  <div className="panel min-w-0 p-4">
                    <h3 className="font-bold">Los que menos se venden</h3>
                    <HBars
                      format={eur}
                      rows={[...report.items].sort((a, b) => a.revenue - b.revenue).slice(0, 5).map((i) => ({ label: i.name, value: i.revenue, note: `${num(i.qty)} uds` }))}
                    />
                    {unsold.length > 0 && (
                      <p className="mt-3 rounded-lg bg-cream p-3 text-sm">
                        <strong>Sin ninguna venta en el periodo:</strong> {unsold.map((m) => m.name).join(', ')}. Valora retirarlos de la carta o promocionarlos.
                      </p>
                    )}
                  </div>
                </div>
              </Section>

              <Section id="equipo" title="Equipo" hint="Quién vende, quién sirve y quién cobra. Las ventas se atribuyen a quien tomó el pedido.">
                <h3 className="mb-2 font-bold">Camareros</h3>
                <DataTable
                  caption="Rendimiento de los camareros"
                  columns={[
                    { head: 'Camarero' },
                    { head: 'Ventas', align: 'right' },
                    { head: 'Cuentas', align: 'right' },
                    { head: 'Ticket medio', align: 'right' },
                    { head: 'Servidos', align: 'right' },
                    { head: 'Tiempo en servir', align: 'right' },
                    { head: 'Horas en sala', align: 'right' },
                    { head: 'Ventas por hora', align: 'right' },
                  ]}
                  rows={report.waiters.map((w, i) => [
                    <>
                      {w.name}
                      {i === 0 && w.revenue > 0 && <span className="ml-2 rounded-full bg-khaki px-2 py-0.5 text-xs font-bold text-cream">Más ventas</span>}
                    </>,
                    eur(w.revenue),
                    num(w.accounts),
                    eur(w.avgTicket),
                    num(w.delivered),
                    minutes(w.avgServeMin),
                    w.floorHours == null ? '—' : `${w.floorHours.toLocaleString('es-ES')} h`,
                    w.revenuePerHour == null ? '—' : eur(w.revenuePerHour),
                  ])}
                />
                <p className="mt-2 text-sm text-muted">
                  «Tiempo en servir» es lo que pasa desde que cocina o barra marca el ticket como listo hasta que el camarero lo entrega. «Ventas por hora» divide las ventas entre las horas fichadas en sala.
                </p>

                <h3 className="mb-2 mt-6 font-bold">Caja</h3>
                <DataTable
                  caption="Cobros por persona de caja"
                  columns={[{ head: 'Persona' }, { head: 'Cuentas', align: 'right' }, { head: 'Cobrado', align: 'right' }, { head: 'Efectivo', align: 'right' }, { head: 'Tarjeta', align: 'right' }]}
                  rows={report.cashiers.map((c) => [c.name, num(c.accounts), eur(c.collected), eur(c.cash), eur(c.card)])}
                />

                <h3 className="mb-2 mt-6 font-bold">Horas fichadas</h3>
                <DataTable
                  caption="Horas fichadas por persona y zona"
                  columns={[{ head: 'Persona' }, { head: 'Zona' }, { head: 'Horas', align: 'right' }]}
                  rows={report.staffHours.map((h) => [h.name, AREA_LABEL[h.area as Area] ?? h.area, `${h.hours.toLocaleString('es-ES')} h`])}
                  empty="Nadie ha fichado en este periodo."
                />
              </Section>

              <Section id="cocina" title="Cocina y barra" hint={`Velocidad de preparación. Un ticket se considera retrasado si tarda más de ${report.lateMinutes} minutos en estar listo desde que se pide.`}>
                <div className="grid gap-4 md:grid-cols-2">
                  {report.stations.map((s) => (
                    <div key={s.station} className="panel p-4">
                      <h3 className="text-xl font-bold">{STATION_LABEL[s.station]}</h3>
                      <dl className="mt-2">
                        <Stat label="Tickets" value={num(s.tickets)} />
                        <Stat label="Espera hasta empezar" value={minutes(s.avgWaitMin)} />
                        <Stat label="Preparación" value={minutes(s.avgPrepMin)} />
                        <Stat label="Desde que se pide hasta que está listo" value={minutes(s.avgTotalMin)} />
                        <Stat label="Tickets retrasados" value={pct(s.lateRate)} />
                        <Stat label="Espera en pasar a mesa" value={minutes(s.avgServeMin)} />
                      </dl>
                    </div>
                  ))}
                </div>
                <h3 className="mb-2 mt-6 font-bold">Quién prepara</h3>
                <DataTable
                  caption="Tickets preparados por persona"
                  columns={[{ head: 'Persona' }, { head: 'Estación' }, { head: 'Tickets', align: 'right' }, { head: 'Preparación media', align: 'right' }]}
                  rows={report.cooks.map((c) => [c.name, STATION_LABEL[c.station], num(c.tickets), minutes(c.avgPrepMin)])}
                />
              </Section>

              <Section id="iva" title="IVA" hint="Desglose de lo cobrado por tipo de IVA (los precios ya lo incluyen). Orientativo: no sustituye a la contabilidad fiscal.">
                <DataTable
                  caption="IVA repercutido por tipo"
                  columns={[{ head: 'Tipo' }, { head: 'Base imponible', align: 'right' }, { head: 'Cuota IVA', align: 'right' }, { head: 'Total cobrado', align: 'right' }]}
                  rows={[
                    ...report.vat.map((v) => [`${v.rate} %`, eur(v.base), eur(v.tax), eur(v.gross)]),
                    ['Total', eur(report.vat.reduce((a, v) => a + v.base, 0)), eur(report.vat.reduce((a, v) => a + v.tax, 0)), eur(report.vat.reduce((a, v) => a + v.gross, 0))],
                  ]}
                />
              </Section>

              <Section id="mesas" title="Mesas" hint="Qué mesas rinden más y cuánto tiempo las ocupa cada cuenta.">
                <DataTable
                  caption="Rendimiento por mesa"
                  columns={[{ head: 'Mesa' }, { head: 'Ventas', align: 'right' }, { head: 'Cuentas', align: 'right' }, { head: 'Ticket medio', align: 'right' }, { head: 'Tiempo medio en mesa', align: 'right' }]}
                  rows={report.tables.map((t) => [t.table, eur(t.revenue), num(t.accounts), eur(t.avgTicket), minutes(t.avgStayMin)])}
                />
              </Section>
            </>
          )}
        </div>
      )}
    </main>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline border-b border-line py-1.5 last:border-0">
      <dt className="flex-1 text-muted">{label}</dt>
      <dd className="num text-2xl">{value}</dd>
    </div>
  )
}

/** Frases automáticas con lo más relevante del periodo. */
function buildInsights(r: Report): string[] {
  const out: string[] = []
  if (r.totals.accounts === 0) return out
  if (r.range.days > 1) {
    const best = r.byDay.reduce((a, b) => (b.revenue > a.revenue ? b : a))
    out.push(`Mejor día: ${longDay(best.day)}, con ${eur(best.revenue)} en ${best.accounts} cuentas.`)
    const wd = r.byWeekday.reduce((a, b) => (b.revenue > a.revenue ? b : a))
    out.push(`El día de la semana que más factura es el ${WEEKDAY[wd.dow].toLowerCase()}.`)
  }
  const hour = r.byHour.reduce((a, b) => (b.tickets > a.tickets ? b : a))
  if (hour.tickets > 0) out.push(`Hora punta de pedidos: de ${String(hour.hour).padStart(2, '0')}:00 a ${String(hour.hour + 1).padStart(2, '0')}:00 (${num(hour.tickets)} tickets).`)
  if (r.items[0]) out.push(`Producto que más factura: ${r.items[0].name} (${eur(r.items[0].revenue)}, ${num(r.items[0].qty)} unidades).`)
  const top = r.waiters.find((w) => w.revenue > 0)
  if (top && r.waiters.filter((w) => w.revenue > 0).length > 1) out.push(`Quien más ha vendido: ${top.name}, con ${eur(top.revenue)} y un ticket medio de ${eur(top.avgTicket)}.`)
  const fast = r.waiters.filter((w) => w.avgServeMin != null && w.delivered >= 10).sort((a, b) => (a.avgServeMin ?? 0) - (b.avgServeMin ?? 0))[0]
  if (fast) out.push(`Quien sirve más rápido: ${fast.name}, con ${minutes(fast.avgServeMin)} de media desde que el ticket está listo.`)
  const slow = r.stations.filter((s) => (s.lateRate ?? 0) >= 0.15).sort((a, b) => (b.lateRate ?? 0) - (a.lateRate ?? 0))[0]
  if (slow) out.push(`Atención: el ${pct(slow.lateRate)} de los tickets de ${STATION_LABEL[slow.station].toLowerCase()} tardan más de ${r.lateMinutes} minutos.`)
  return out
}
