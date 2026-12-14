import { API_URL, ApiError, api, getToken } from './api'

export interface Totals {
  revenue: number
  accounts: number
  tickets: number
  items: number
  cash: number
  card: number
  avgTicket: number
  avgStayMin: number | null
}

export interface Report {
  range: { from: string; to: string; days: number; tz: string }
  totals: Totals & { pending: number }
  previous: Totals
  byDay: { day: string; revenue: number; accounts: number }[]
  byHour: { hour: number; revenue: number; tickets: number }[]
  byWeekday: { dow: number; revenue: number; accounts: number }[]
  items: { itemId: string; name: string; category: string; categoryName: string; station: 'kitchen' | 'bar'; qty: number; revenue: number }[]
  vat: { rate: number; gross: number; base: number; tax: number }[]
  categories: { category: string; name: string; qty: number; revenue: number }[]
  waiters: {
    userId: number | null
    name: string
    tickets: number
    accounts: number
    revenue: number
    items: number
    avgTicket: number
    delivered: number
    avgServeMin: number | null
    floorHours: number | null
    revenuePerHour: number | null
  }[]
  cashiers: { userId: number | null; name: string; accounts: number; collected: number; cash: number; card: number }[]
  stations: {
    station: 'kitchen' | 'bar'
    tickets: number
    avgWaitMin: number | null
    avgPrepMin: number | null
    avgTotalMin: number | null
    avgServeMin: number | null
    lateRate: number | null
  }[]
  cooks: { userId: number | null; name: string; station: 'kitchen' | 'bar'; tickets: number; avgPrepMin: number | null }[]
  tables: { table: string; accounts: number; revenue: number; avgTicket: number; avgStayMin: number | null }[]
  staffHours: { userId: number | null; name: string; area: string; hours: number }[]
  lateMinutes: number
}

const tz = () => {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Madrid'
  } catch {
    return 'Europe/Madrid'
  }
}
const query = (from: string, to: string) => `from=${from}&to=${to}&tz=${encodeURIComponent(tz())}`

export const fetchReport = (tenantId: string, from: string, to: string) =>
  api<Report>(`/api/t/${tenantId}/reports?${query(from, to)}`)

/** Descarga el CSV de ventas (necesita el token, así que no puede ser un simple enlace). */
export async function downloadSalesCsv(tenantId: string, from: string, to: string) {
  const token = getToken()
  const res = await fetch(`${API_URL}/api/t/${tenantId}/reports/sales.csv?${query(from, to)}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
  if (!res.ok) throw new ApiError(res.status, 'No se pudo generar el archivo')
  const url = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = url
  a.download = `ventas-${from}-${to}.csv`
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 5000)
}

// ---- fechas (en la zona horaria del navegador) ----
export const ymd = (d: Date) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
export const addDays = (d: Date, n: number) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n)

export type Preset = 'today' | '7d' | '30d' | 'month' | 'lastMonth'
export const PRESET_LABEL: Record<Preset, string> = {
  today: 'Hoy',
  '7d': '7 días',
  '30d': '30 días',
  month: 'Este mes',
  lastMonth: 'Mes pasado',
}

export function presetRange(p: Preset, now = new Date()): { from: string; to: string } {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  switch (p) {
    case 'today':
      return { from: ymd(today), to: ymd(today) }
    case '7d':
      return { from: ymd(addDays(today, -6)), to: ymd(today) }
    case '30d':
      return { from: ymd(addDays(today, -29)), to: ymd(today) }
    case 'month':
      return { from: ymd(new Date(today.getFullYear(), today.getMonth(), 1)), to: ymd(today) }
    case 'lastMonth':
      return {
        from: ymd(new Date(today.getFullYear(), today.getMonth() - 1, 1)),
        to: ymd(new Date(today.getFullYear(), today.getMonth(), 0)),
      }
  }
}

export const minutes = (m: number | null | undefined) => (m == null ? '—' : `${m.toLocaleString('es-ES', { maximumFractionDigits: 1 })} min`)
export const pct = (v: number | null | undefined) => (v == null ? '—' : `${Math.round(v * 100)} %`)
export const WEEKDAY = ['', 'Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']
export const shortDay = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('es-ES', { day: 'numeric', month: 'short' })
}
export const longDay = (iso: string) => {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long' })
}
