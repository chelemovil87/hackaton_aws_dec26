import { LogoMark } from './Logo'
import { useCallback, useEffect, useState } from 'react'
import { Navigate, NavLink, Outlet, useLocation, useParams } from 'react-router-dom'
import Icon from './Icon'
import Toasts from './Toasts'
import { api, ApiError } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useTitle } from '../lib/hooks'
import {
  canOpen, HOME_SCREEN, PHONE_SCREENS, ROLE_LABEL, SCREEN_PATH, SCREEN_SHORT, SCREEN_TITLE, screenOfPath, screensFor,
} from '../lib/roles'
import type { Tenant } from '../lib/types'

/**
 * Entrada a un negocio: exige sesión y pertenencia, carga su configuración y solo deja abrir
 * las pantallas que permite el rol. Cocina y turnos van a pantalla completa (televisión).
 * (La seguridad real está en el servidor; esto evita enseñar pantallas que fallarían.)
 */
export default function TenantLayout() {
  const { tenantId = '' } = useParams()
  const { user, memberships, ready, logout } = useAuth()
  const { pathname } = useLocation()
  const membership = memberships.find((m) => m.tenantId === tenantId)
  const role = membership?.role

  const [tenant, setTenant] = useState<Tenant | null>(null)
  const [error, setError] = useState('')

  const screen = screenOfPath(pathname)
  useTitle(screen && tenant ? `${SCREEN_TITLE[screen]} · ${tenant.name}` : 'CloudPOS')

  const reload = useCallback(
    () =>
      api<Tenant>(`/api/t/${tenantId}/config`)
        .then((t) => {
          setTenant(t)
          setError('')
        })
        .catch((e: ApiError) => setError(e.message)),
    [tenantId],
  )

  useEffect(() => {
    if (role) void reload()
  }, [role, reload])

  if (!ready) return <p className="p-8 text-muted">Cargando…</p>
  if (!user) return <Navigate to="/login" replace state={{ from: pathname }} />
  if (!membership || !role) return <Navigate to="/" replace />

  const home = `/t/${tenantId}/${SCREEN_PATH[HOME_SCREEN[role]]}`
  if (!screen || !canOpen(role, screen)) return <Navigate to={home} replace />

  if (error) {
    return (
      <main id="main" className="mx-auto max-w-md p-8">
        <p role="alert" className="rounded-xl bg-late p-4 font-semibold text-paper">{error}</p>
        <button onClick={() => void reload()} className="btn btn-primary mt-4">
          Reintentar
        </button>
      </main>
    )
  }
  if (!tenant) return <p className="p-8 text-muted">Cargando negocio…</p>

  // Cocina, barra y «para servir» son pantallas de televisión: sin cabecera ni navegación.
  if (screen === 'kds' || screen === 'bar' || screen === 'queue') {
    return (
      <>
        <Outlet key={tenant.id} context={{ ...tenant, role, reload }} />
        <Toasts />
      </>
    )
  }

  const link = (s: (typeof PHONE_SCREENS)[number], variant: 'top' | 'bottom') => (
    <NavLink
      key={s}
      to={SCREEN_PATH[s]}
      className={({ isActive }) =>
        variant === 'top'
          ? `inline-flex min-h-touch items-center rounded-lg px-3 text-sm font-bold ${isActive ? 'bg-straw text-khaki' : 'text-cream hover:bg-ink'}`
          : `flex min-h-touch flex-1 flex-col items-center justify-center rounded-lg px-1 py-1.5 text-xs font-bold ${isActive ? 'bg-straw text-khaki' : 'text-cream'}`
      }
    >
      {variant === 'bottom' && <Icon name={s} />}
      {variant === 'top' ? SCREEN_TITLE[s] : SCREEN_SHORT[s]}
    </NavLink>
  )

  return (
    <div className="flex min-h-screen flex-col pb-24 lg:pb-0">
      <a href="#main" className="skip-link">
        Saltar al contenido
      </a>
      <header className="bg-khaki text-cream print:hidden">
        <div className="mx-auto flex max-w-7xl items-center px-4 py-2">
          <NavLink to="/" className="num mr-4 flex items-center gap-2 text-2xl" aria-label="CloudPOS, mis negocios">
            <LogoMark className="h-8 w-8" />
            CloudPOS
          </NavLink>
          <span className="min-w-0 truncate font-semibold">{tenant.name}</span>
          <nav className="ml-6 hidden lg:flex" aria-label="Pantallas">
            {screensFor(role).map((s) => (
              <span key={s} className="mr-1">{link(s, 'top')}</span>
            ))}
          </nav>
          <div className="ml-auto flex items-center pl-3 text-sm">
            <span className="mr-3 hidden sm:inline">
              {user.name} · {ROLE_LABEL[role]}
            </span>
            <button onClick={logout} className="btn-ondark">
              Salir
            </button>
          </div>
        </div>
      </header>

      <Outlet key={tenant.id} context={{ ...tenant, role, reload }} />

      <nav
        className="fixed inset-x-0 bottom-0 z-30 flex bg-khaki px-2 pt-1.5 lg:hidden print:hidden"
        style={{ paddingBottom: 'max(0.5rem, env(safe-area-inset-bottom))' }}
        aria-label="Pantallas"
      >
        {screensFor(role)
          .filter((s) => PHONE_SCREENS.includes(s))
          .map((s) => link(s, 'bottom'))}
      </nav>
      <Toasts />
    </div>
  )
}
