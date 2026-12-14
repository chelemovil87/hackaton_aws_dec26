const money = new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' })

export const eur = (cents: number) => money.format(cents / 100)

export function elapsed(from: number, now: number) {
  const s = Math.max(0, Math.floor((now - from) / 1000))
  const minutes = Math.floor(s / 60)
  return { minutes, label: `${String(minutes).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}` }
}

export function duration(ms: number) {
  const minutes = Math.max(0, Math.round(ms / 60_000))
  const h = Math.floor(minutes / 60)
  return h ? `${h} h ${String(minutes % 60).padStart(2, '0')} min` : `${minutes} min`
}

export const day = (ts: number) =>
  new Date(ts).toLocaleDateString('es-ES', { weekday: 'short', day: 'numeric', month: 'short' })

export const clock = (ts: number) =>
  new Date(ts).toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
