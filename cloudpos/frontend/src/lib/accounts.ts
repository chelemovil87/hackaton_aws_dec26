import type { Order, OrderLine, PaymentMethod } from './types'

/** Cuenta de una mesa: todos los tickets (cocina y barra, de todas las rondas) hasta que se cobra. */
export interface Account {
  id: number
  table: string
  orders: Order[]
  /** Líneas de todos los tickets, agrupadas por artículo */
  lines: OrderLine[]
  total: number
  openedAt: number
  paidAt?: number
  paymentMethod?: PaymentMethod
  /** Tickets que todavía no se han servido en mesa */
  unserved: number
}

export function buildAccounts(orders: Order[]): Account[] {
  const byId = new Map<number, Order[]>()
  for (const o of orders) byId.set(o.accountId, [...(byId.get(o.accountId) ?? []), o])
  const accounts: Account[] = []
  byId.forEach((list, id) => {
    const merged = new Map<string, OrderLine>()
    for (const o of list)
      for (const l of o.lines) {
        const m = merged.get(l.itemId)
        merged.set(l.itemId, m ? { ...m, qty: m.qty + l.qty } : { ...l })
      }
    const lines = Array.from(merged.values())
    const paid = list.find((o) => o.paidAt)
    accounts.push({
      id,
      table: list[0].table,
      orders: [...list].sort((a, b) => a.number - b.number),
      lines,
      total: lines.reduce((s, l) => s + l.price * l.qty, 0),
      openedAt: Math.min(...list.map((o) => o.createdAt)),
      paidAt: paid?.paidAt,
      paymentMethod: paid?.paymentMethod,
      unserved: list.filter((o) => o.status !== 'delivered').length,
    })
  })
  return accounts
}

export const isOpen = (a: Account) => a.paidAt === undefined
