import { LogoMark } from '../components/Logo'
import { Link, Navigate } from 'react-router-dom'
import { QRCodeSVG } from 'qrcode.react'
import Icon from '../components/Icon'
import { useAuth } from '../lib/auth'
import { useTitle } from '../lib/hooks'
import { ROLE_LABEL, SCREEN_PATH, SCREEN_TITLE, SCREEN_WHERE, screensFor } from '../lib/roles'

export default function Home() {
  const { user, memberships, ready, logout } = useAuth()
  const isLocal = ['localhost', '127.0.0.1'].includes(location.hostname)
  useTitle('Mis negocios · CloudPOS')

  if (!ready) return <p className="p-8 text-muted">Cargando…</p>
  if (!user) return <Navigate to="/login" replace />

  return (
    <div className="min-h-screen">
      <a href="#main" className="skip-link">
        Saltar al contenido
      </a>
      <header className="bg-khaki text-cream">
        <div className="mx-auto flex max-w-7xl items-center px-4 py-3">
          <span className="num flex items-center gap-2 text-3xl text-paper">
            <LogoMark className="h-9 w-9" />
            CloudPOS
          </span>
          <span className="ml-auto mr-3 hidden sm:inline">{user.name}</span>
          <button onClick={logout} className="btn-ondark ml-auto sm:ml-0">
            Salir
          </button>
        </div>
      </header>

      <main id="main" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-8">
        <h1 className="text-3xl font-bold">Mis negocios</h1>
        <p className="mt-2 max-w-xl text-lg text-muted">
          Abre cada pantalla en su dispositivo: pulsa la tarjeta o escanea el código QR e inicia sesión.
        </p>
        {isLocal && (
          <p className="mt-3 max-w-xl rounded-lg bg-straw p-3 text-sm text-ink">
            Para escanear los códigos desde otro dispositivo, abre esta página con la IP de tu equipo en lugar de localhost.
          </p>
        )}

        {memberships.length === 0 && <p className="mt-10 text-muted">Tu cuenta no está vinculada a ningún negocio todavía.</p>}

        {memberships.map((m) => (
          <section key={m.tenantId} className="mt-10" aria-labelledby={`t-${m.tenantId}`}>
            <h2 id={`t-${m.tenantId}`} className="text-2xl font-bold">
              {m.tenantName} <span className="text-base font-semibold text-muted">· {ROLE_LABEL[m.role]}</span>
            </h2>
            <ul className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {screensFor(m.role).map((s) => {
                const to = `/t/${m.tenantId}/${SCREEN_PATH[s]}`
                return (
                  <li key={s}>
                    <Link to={to} className="panel flex h-full items-center p-4 hover:bg-cream">
                      <span className="mr-4 flex size-12 shrink-0 items-center justify-center rounded-lg bg-khaki text-cream">
                        <Icon name={s} />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block text-lg font-bold">{SCREEN_TITLE[s]}</span>
                        <span className="block text-sm text-muted">{SCREEN_WHERE[s]}</span>
                      </span>
                      <QRCodeSVG value={`${location.origin}${to}`} size={72} bgColor="#FDFBF1" fgColor="#1B2A22" role="img" aria-label={`Código QR para abrir ${SCREEN_TITLE[s]} en otro dispositivo`} className="ml-3 hidden shrink-0 sm:block" />
                    </Link>
                  </li>
                )
              })}
            </ul>
          </section>
        ))}
      </main>
    </div>
  )
}
