import type { Role } from './types'

export type Screen = 'orders' | 'kds' | 'bar' | 'queue' | 'cashier' | 'team' | 'reports' | 'admin'

/** Misma tabla de permisos que el backend (app/deps.py). El servidor es quien la hace cumplir. */
export const SCREEN_ROLES: Record<Screen, Role[]> = {
  orders: ['owner', 'admin', 'waiter', 'cashier'],
  kds: ['owner', 'admin', 'kitchen'],
  bar: ['owner', 'admin', 'kitchen'],
  queue: ['owner', 'admin', 'waiter', 'kitchen', 'cashier'],
  cashier: ['owner', 'admin', 'cashier'],
  team: ['owner', 'admin', 'waiter', 'kitchen', 'cashier'],
  reports: ['owner', 'admin'],
  admin: ['owner', 'admin'],
}

export const SCREEN_PATH: Record<Screen, string> = {
  orders: 'pos/orders',
  kds: 'pos/kds',
  bar: 'pos/bar',
  queue: 'pos/queue',
  cashier: 'pos/cashier',
  team: 'team',
  reports: 'reports',
  admin: 'admin',
}

export const SCREEN_TITLE: Record<Screen, string> = {
  orders: 'Comandas',
  kds: 'Cocina',
  bar: 'Barra',
  queue: 'Para servir',
  cashier: 'Caja',
  team: 'Equipo',
  reports: 'Informes',
  admin: 'Administración',
}

export const SCREEN_WHERE: Record<Screen, string> = {
  orders: 'Móvil o tablet de sala',
  kds: 'Televisión de la cocina',
  bar: 'Pantalla de la barra',
  queue: 'Pantalla de sala: lo que ya está listo',
  cashier: 'Ordenador de caja',
  team: 'Quién está en sala, cocina, barra y caja',
  reports: 'Ventas, equipo, cocina y contabilidad',
  admin: 'Carta, mesas y equipo',
}

export const HOME_SCREEN: Record<Role, Screen> = {
  owner: 'admin',
  admin: 'admin',
  waiter: 'orders',
  kitchen: 'kds',
  cashier: 'cashier',
}

export const ROLE_LABEL: Record<Role, string> = {
  owner: 'Propietario',
  admin: 'Administrador',
  waiter: 'Camarero',
  kitchen: 'Cocina y barra',
  cashier: 'Caja',
}

/** Pantallas que tienen sentido en un móvil o tablet: cocina y turnos son para televisión. */
export const PHONE_SCREENS: Screen[] = ['orders', 'cashier', 'team', 'reports', 'admin']

export const SCREEN_SHORT: Record<Screen, string> = {
  orders: 'Comandas',
  kds: 'Cocina',
  bar: 'Barra',
  queue: 'Servir',
  cashier: 'Caja',
  team: 'Equipo',
  reports: 'Informes',
  admin: 'Admin',
}

export const canOpen = (role: Role, screen: Screen) => SCREEN_ROLES[screen].includes(role)

export const screensFor = (role: Role) =>
  (Object.keys(SCREEN_ROLES) as Screen[]).filter((s) => canOpen(role, s))

export function screenOfPath(pathname: string): Screen | null {
  const last = pathname.replace(/\/$/, '').split('/').pop()
  return last && last in SCREEN_ROLES ? (last as Screen) : null
}
