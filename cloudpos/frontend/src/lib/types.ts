export type Status = 'received' | 'preparing' | 'ready' | 'delivered'
/** A qué pantalla va un ticket: la cocina prepara la comida, la barra las bebidas. */
export type Station = 'kitchen' | 'bar'
/** Identificador de una categoría de la carta (cada local define las suyas). */
export type Category = string
export type PaymentMethod = 'cash' | 'card'
export type Role = 'owner' | 'admin' | 'waiter' | 'kitchen' | 'cashier'

export interface MenuItem {
  id: string
  name: string
  /** Precio en céntimos para evitar errores de coma flotante */
  price: number
  category: Category
  station: Station
}

/** Categoría de la carta: `station` es la pantalla por defecto de sus artículos nuevos. */
export interface MenuCategory {
  id: Category
  name: string
  station: Station
}

export interface AdminCategory extends MenuCategory {
  items: number
}

export interface Tenant {
  id: string
  name: string
  tables: string[]
  categories: MenuCategory[]
  menu: MenuItem[]
}

export interface OrderLine {
  itemId: string
  name: string
  price: number
  qty: number
}

export interface Order {
  id: string
  number: number
  tenantId: string
  /** Cuenta de la mesa a la que pertenece el ticket; se cierra al cobrar */
  accountId: number
  station: Station
  table: string
  lines: OrderLine[]
  note?: string
  status: Status
  createdAt: number
  updatedAt: number
  paidAt?: number
  paymentMethod?: PaymentMethod
}

export interface User {
  id: number
  name: string
  email: string
}

export interface Membership {
  tenantId: string
  tenantName: string
  role: Role
}

export type Vat = 0 | 4 | 10 | 21

/** Tipos de IVA en España (el precio de la carta ya lo incluye). */
export const VAT_RATES: Vat[] = [10, 21, 4, 0]

export interface AdminMenuItem extends MenuItem {
  vat: Vat
  active: boolean
}

export type Area = 'floor' | 'kitchen' | 'bar' | 'cashier' | 'break'

export interface Presence {
  userId: number
  name: string
  role: Role
  /** null = fuera */
  area: Area | null
  since: number | null
}

export interface ShiftRecord {
  id: number
  userId: number | null
  name: string
  area: Area
  startedAt: number
  endedAt: number | null
}

export const AREA_LABEL: Record<Area | 'out', string> = {
  floor: 'Sala',
  kitchen: 'Cocina',
  bar: 'Barra',
  cashier: 'Caja',
  break: 'Descanso',
  out: 'Fuera',
}

export interface StaffMember {
  id: number
  name: string
  email: string
  role: Role
}

export const STATUS_LABEL: Record<Status, string> = {
  received: 'Recibido',
  preparing: 'En preparación',
  ready: 'Listo',
  delivered: 'Entregado',
}

export const STATION_LABEL: Record<Station, string> = { kitchen: 'Cocina', bar: 'Barra' }

export const orderTotal = (o: Order) => o.lines.reduce((sum, l) => sum + l.price * l.qty, 0)
