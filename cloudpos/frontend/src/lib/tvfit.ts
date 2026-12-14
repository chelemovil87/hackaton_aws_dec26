import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import type { Order } from './types'

/**
 * Reparto automático de las comandas en la pantalla de cocina ("lienzo").
 *
 * Calcula cuántas columnas usar y qué tamaño de letra (px) hace falta para que TODAS las comandas
 * quepan sin scroll, estimando la altura de cada ticket (sin medir el DOM, para evitar bucles).
 * Si hay tantas que ni con la letra mínima caben, se queda en el mínimo y la zona permite desplazarse.
 * Solo usa JavaScript ES2015, compatible con las TV antiguas.
 */
const MIN_CELL_EM = 18 // ancho mínimo cómodo de un ticket
const MAX_CELL_EM = 26 // para que con pocas comandas no se estiren a todo el ancho
const MIN_FONT = 9
const SAFETY = 0.98

export type Fit = { fontPx: number; cellPx: number; cols: number }

function ticketHeightEm(o: Order, cellEm: number): number {
  const textEm = cellEm - 0.8 - 1.8 - 3.3
  const cpl = Math.max(4, Math.floor(textEm / 0.62))
  let h = 12.2 // barra, cabecera, etiquetas, botón y rellenos
  for (const l of o.lines) h += 2.4 + 1.5 * (Math.ceil(l.name.length / cpl) - 1)
  if (o.note) h += 1.3 + 1.3 * Math.ceil(('Nota: ' + o.note).length / Math.max(4, Math.floor((cellEm - 3.2) / 0.58)))
  return h
}

export function computeFit(orders: Order[], w: number, h: number): Fit {
  const n = Math.max(1, orders.length)
  const fontMax = Math.max(12, Math.min(30, w * 0.0125))
  for (let f = Math.floor(fontMax); f >= MIN_FONT; f--) {
    const colsMax = Math.max(1, Math.floor(w / (MIN_CELL_EM * f)))
    // probamos con el menor número de columnas que quepa, para tickets lo más anchos y legibles posible
    for (let c = 1; c <= Math.min(n, colsMax); c++) {
      const cellPx = Math.min(Math.floor(w / c), MAX_CELL_EM * f)
      const cellEm = cellPx / f
      let total = 0
      for (let i = 0; i < orders.length; i += c) {
        let row = 0
        for (let j = i; j < Math.min(i + c, orders.length); j++) row = Math.max(row, ticketHeightEm(orders[j], cellEm))
        total += row
      }
      if (total * SAFETY * f <= h) return { fontPx: f, cellPx, cols: c }
    }
  }
  const colsMax = Math.max(1, Math.floor(w / (MIN_CELL_EM * MIN_FONT)))
  const cols = Math.min(n, colsMax)
  return { fontPx: MIN_FONT, cellPx: Math.min(Math.floor(w / cols), MAX_CELL_EM * MIN_FONT), cols }
}

/** Devuelve la referencia de la zona del lienzo y el reparto calculado para su tamaño actual. */
export function useTvFit(orders: Order[]) {
  const ref = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ w: 1280, h: 600 })

  useLayoutEffect(() => {
    const measure = () => {
      const el = ref.current
      if (el) setSize({ w: el.clientWidth - 12, h: el.clientHeight - 12 })
    }
    measure()
    window.addEventListener('resize', measure)
    return () => window.removeEventListener('resize', measure)
  }, [])

  // la cabecera puede cambiar de alto al cargar las fuentes
  useEffect(() => {
    const t = window.setTimeout(() => {
      const el = ref.current
      if (el) setSize({ w: el.clientWidth - 12, h: el.clientHeight - 12 })
    }, 600)
    return () => window.clearTimeout(t)
  }, [])

  return { ref, fit: computeFit(orders, size.w, size.h) }
}
