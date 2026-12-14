import type { ReactNode } from 'react'

export interface Datum {
  label: string
  value: number
  /** Texto corto bajo la barra; por defecto, la etiqueta */
  tick?: string
}

/**
 * Barras verticales en SVG sin librerías. Es accesible: el gráfico es una imagen con descripción
 * y debajo hay una tabla con los mismos datos para lectores de pantalla (WCAG 1.1.1 y 1.4.1).
 */
export function BarChart({
  data,
  format,
  title,
  unit = 'Importe',
  height = 180,
}: {
  data: Datum[]
  format: (v: number) => string
  title: string
  unit?: string
  height?: number
}) {
  const max = Math.max(1, ...data.map((d) => d.value))
  const n = data.length
  const W = 640
  const pad = { l: 4, r: 4, t: 14, b: 22 }
  const bw = (W - pad.l - pad.r) / n
  const top = data.reduce((best, d, i) => (d.value > data[best].value ? i : best), 0)
  const every = Math.ceil(n / 12) // etiquetas del eje: como mucho ~12
  const peak = data[top]

  return (
    <figure className="m-0">
      <svg
        viewBox={`0 0 ${W} ${height}`}
        className="block w-full"
        role="img"
        aria-label={`${title}. Máximo: ${peak.label}, ${format(peak.value)}.`}
      >
        <line x1={0} x2={W} y1={height - pad.b} y2={height - pad.b} stroke="#6B7C70" strokeWidth={1} />
        {data.map((d, i) => {
          const h = Math.max(d.value > 0 ? 2 : 0, ((height - pad.t - pad.b) * d.value) / max)
          const x = pad.l + i * bw
          const isTop = i === top && d.value > 0
          return (
            <g key={i}>
              <rect x={x + bw * 0.12} y={height - pad.b - h} width={bw * 0.76} height={h} rx={2} fill={isTop ? '#143A2C' : '#1E7A4E'}>
                <title>{`${d.label}: ${format(d.value)}`}</title>
              </rect>
              {i % every === 0 && (
                <text x={x + bw / 2} y={height - 6} textAnchor="middle" fontSize={11} fill="#4B5B51">
                  {d.tick ?? d.label}
                </text>
              )}
            </g>
          )
        })}
        {peak.value > 0 && (
          <text x={pad.l + top * bw + bw / 2} y={Math.max(11, height - pad.b - ((height - pad.t - pad.b) * peak.value) / max - 4)} textAnchor="middle" fontSize={11} fontWeight={700} fill="#1B2A22">
            {format(peak.value)}
          </text>
        )}
      </svg>
      <figcaption className="sr-only">
        <table>
          <caption>{title}</caption>
          <thead>
            <tr>
              <th scope="col">Periodo</th>
              <th scope="col">{unit}</th>
            </tr>
          </thead>
          <tbody>
            {data.map((d, i) => (
              <tr key={i}>
                <th scope="row">{d.label}</th>
                <td>{format(d.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </figcaption>
    </figure>
  )
}

/** Ranking en barras horizontales: etiqueta, barra proporcional y valor en texto. */
export function HBars({
  rows,
  format,
  empty = 'Sin datos en este periodo.',
}: {
  rows: { label: string; value: number; note?: string }[]
  format: (v: number) => string
  empty?: string
}) {
  if (rows.length === 0) return <p className="rounded-lg bg-cream p-3 text-muted">{empty}</p>
  const max = Math.max(1, ...rows.map((r) => r.value))
  return (
    <ul className="m-0 list-none p-0">
      {rows.map((r, i) => (
        <li key={i} className="py-1.5">
          <div className="flex items-baseline">
            <span className="min-w-0 flex-1 truncate font-semibold">{r.label}</span>
            <span className="num ml-3 text-xl">{format(r.value)}</span>
          </div>
          <div className="mt-1 h-2.5 rounded-full bg-cream" aria-hidden="true">
            <div className="h-2.5 rounded-full bg-brand" style={{ width: `${Math.max(2, (100 * r.value) / max)}%` }} />
          </div>
          {r.note && <div className="mt-0.5 text-sm text-muted">{r.note}</div>}
        </li>
      ))}
    </ul>
  )
}

/** Variación frente al periodo anterior. Lleva flecha y texto, no solo color. */
export function Delta({ now, before }: { now: number; before: number }) {
  if (before === 0) return <span className="text-sm text-muted">{now === 0 ? 'Sin cambios' : 'Sin periodo anterior con ventas'}</span>
  const d = (now - before) / before
  const r = Math.round(d * 100)
  // Un salto enorme casi siempre significa que el periodo anterior es parcial (negocio nuevo): no es comparable.
  if (Math.abs(r) >= 500) return <span className="text-sm text-muted">Periodo anterior con muy pocos datos</span>
  if (r === 0) return <span className="text-sm text-muted">= igual que el periodo anterior</span>
  return (
    <span className={`text-sm font-semibold ${r > 0 ? 'text-ready' : 'text-late'}`}>
      <span aria-hidden="true">{r > 0 ? '▲' : '▼'} </span>
      {r > 0 ? '+' : ''}
      {r} % <span className="font-normal text-muted">{r > 0 ? 'más' : 'menos'} que el periodo anterior</span>
    </span>
  )
}

export function Kpi({ label, value, children }: { label: string; value: string; children?: ReactNode }) {
  return (
    <div className="panel min-w-0 p-4">
      <div className="text-sm font-semibold text-muted">{label}</div>
      <div className="num mt-1 text-3xl sm:text-4xl">{value}</div>
      <div className="mt-1">{children}</div>
    </div>
  )
}

export function Section({ id, title, hint, children }: { id: string; title: string; hint?: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="mt-10">
      <h2 id={id} className="text-2xl font-bold">
        {title}
      </h2>
      {hint && <p className="mt-1 max-w-3xl text-muted">{hint}</p>}
      <div className="mt-4">{children}</div>
    </section>
  )
}

/** Tabla de datos con cabeceras semánticas y desplazamiento horizontal en pantallas pequeñas. */
export function DataTable({
  caption,
  columns,
  rows,
  empty = 'Sin datos en este periodo.',
}: {
  caption: string
  columns: { head: string; align?: 'right' }[]
  rows: ReactNode[][]
  empty?: string
}) {
  if (rows.length === 0) return <p className="rounded-lg bg-cream p-3 text-muted">{empty}</p>
  return (
    <div className="panel overflow-x-auto">
      <table className="w-full min-w-[34rem] border-collapse text-left">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr className="border-b-2 border-khaki">
            {columns.map((c, i) => (
              <th key={i} scope="col" className={`px-3 py-2 text-sm font-bold ${c.align === 'right' ? 'text-right' : ''}`}>
                {c.head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, ri) => (
            <tr key={ri} className="border-b border-line last:border-0">
              {r.map((cell, ci) =>
                ci === 0 ? (
                  <th key={ci} scope="row" className="px-3 py-2 font-semibold">
                    {cell}
                  </th>
                ) : (
                  <td key={ci} className={`px-3 py-2 ${columns[ci].align === 'right' ? 'text-right tabular-nums' : ''}`}>
                    {cell}
                  </td>
                ),
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
