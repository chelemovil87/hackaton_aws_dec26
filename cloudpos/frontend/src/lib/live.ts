/**
 * Pedidos en tiempo real de un negocio: WebSocket (con reconexión) + acciones REST.
 * Las pantallas solo usan `useLiveOrders` y las acciones de este archivo.
 */
import { useEffect, useState } from 'react'
import { api, getToken, handleUnauthorized, WS_URL } from './api'
import type { Order, PaymentMethod, Status } from './types'

// Las acciones propias actualizan al instante, sin esperar al evento del servidor.
const local = new Set<(o: Order) => void>()
const publish = (o: Order) => local.forEach((l) => l(o))

export function useLiveOrders(tenantId: string) {
  const [orders, setOrders] = useState<Order[]>([])
  const [online, setOnline] = useState(false)

  useEffect(() => {
    let ws: WebSocket | null = null
    let closed = false
    let retry = 0
    let retryTimer: ReturnType<typeof setTimeout> | undefined
    let pingTimer: ReturnType<typeof setInterval> | undefined

    const merge = (o: Order) =>
      setOrders((prev) => {
        const i = prev.findIndex((x) => x.id === o.id)
        if (i === -1) return [...prev, o]
        if (prev[i].updatedAt > o.updatedAt) return prev
        const next = [...prev]
        next[i] = o
        return next
      })
    const mine = (o: Order) => {
      if (o.tenantId === tenantId) merge(o)
    }
    local.add(mine)

    const connect = () => {
      ws = new WebSocket(`${WS_URL}/ws/t/${tenantId}`)
      ws.onopen = () => {
        ws?.send(JSON.stringify({ type: 'auth', token: getToken() }))
        pingTimer = setInterval(() => ws?.readyState === WebSocket.OPEN && ws.send('ping'), 25_000)
      }
      ws.onmessage = (e) => {
        if (e.data === 'pong') return
        const msg = JSON.parse(e.data as string)
        if (msg.type === 'snapshot') {
          retry = 0
          setOrders(msg.orders)
          setOnline(true)
        } else if (msg.type === 'order.created' || msg.type === 'order.updated') {
          merge(msg.order)
        }
      }
      ws.onclose = (e) => {
        clearInterval(pingTimer)
        setOnline(false)
        if (closed) return
        if (e.code === 4401) return handleUnauthorized()
        if (e.code === 4403 || e.code === 4404) return // sin acceso: no tiene sentido reintentar
        retryTimer = setTimeout(connect, Math.min(1000 * 2 ** retry++, 15_000))
      }
    }
    connect()

    return () => {
      closed = true
      local.delete(mine)
      clearTimeout(retryTimer)
      clearInterval(pingTimer)
      ws?.close()
    }
  }, [tenantId])

  return { orders, online }
}

/** Envía una ronda a la cuenta de la mesa. El servidor la divide en un ticket de cocina y otro de barra. */
export async function createRound(
  tenantId: string,
  table: string,
  lines: { itemId: string; qty: number }[],
  note?: string,
): Promise<Order[]> {
  const tickets = await api<Order[]>(`/api/t/${tenantId}/orders`, { method: 'POST', body: { table, lines, note } })
  tickets.forEach(publish)
  return tickets
}

export async function setStatus(tenantId: string, number: number, status: Exclude<Status, 'received'>) {
  publish(await api<Order>(`/api/t/${tenantId}/orders/${number}/status`, { method: 'POST', body: { status } }))
}

/** Cobra y cierra la cuenta entera de la mesa (todas sus rondas). */
export async function payAccount(tenantId: string, accountId: number, method: PaymentMethod) {
  const tickets = await api<Order[]>(`/api/t/${tenantId}/accounts/${accountId}/pay`, { method: 'POST', body: { method } })
  tickets.forEach(publish)
}
