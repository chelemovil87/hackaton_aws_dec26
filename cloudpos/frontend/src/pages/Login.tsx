import { LogoMark } from '../components/Logo'
import { useState, type FormEvent } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'
import { useTitle } from '../lib/hooks'

const DEMO = import.meta.env.VITE_DEMO === '1'
const DEMO_ACCOUNTS = [
  ['dueno@la-esquina.demo', 'Propietaria · La Esquina'],
  ['lucia@la-esquina.demo', 'Camarera Lucía · La Esquina'],
  ['sergio@la-esquina.demo', 'Cocinero Sergio · La Esquina'],
  ['caja@la-esquina.demo', 'Caja · La Esquina'],
  ['dueno@burger-norte.demo', 'Propietario · Burger Norte'],
  ['carlos@burger-norte.demo', 'Camarero Carlos · Burger Norte'],
]

export default function Login() {
  const { user, ready, login, register } = useAuth()
  const navigate = useNavigate()
  const from = (useLocation().state as { from?: string } | null)?.from ?? '/'
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [businessName, setBusinessName] = useState('')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useTitle(mode === 'login' ? 'Entrar · CloudPOS' : 'Crear mi negocio · CloudPOS')

  if (ready && user) return <Navigate to={from} replace />

  const submit = async (e?: FormEvent, creds?: { email: string; password: string }) => {
    e?.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (creds) await login(creds.email, creds.password)
      else if (mode === 'login') await login(email, password)
      else await register({ businessName, name, email, password })
      navigate(from, { replace: true })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Algo ha fallado')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen md:grid md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <a href="#main" className="skip-link">
        Saltar al contenido
      </a>
      <div className="bg-khaki px-6 py-8 text-cream md:flex md:flex-col md:justify-between md:p-12">
        <div>
          <p className="num text-5xl text-paper md:text-7xl">CloudPOS</p>
          <LogoMark className="mt-4 h-28 w-28 md:mt-6 md:h-44 md:w-44" />
        </div>
        <p className="mt-3 max-w-sm text-lg md:mt-0 md:text-2xl">
          Comandas, cocina, turnos y caja sincronizados en tiempo real, en cada pantalla de tu local.
        </p>
      </div>

      <main id="main" className="mx-auto w-full max-w-md px-6 py-8 md:flex md:flex-col md:justify-center md:py-12">
        <h1 className="text-3xl font-bold">{mode === 'login' ? 'Entrar' : 'Crear mi negocio'}</h1>

        <div role="group" aria-label="Acceso" className="mt-5 flex">
          <button className="chip rounded-r-none" aria-pressed={mode === 'login'} onClick={() => { setMode('login'); setError('') }}>
            Ya tengo cuenta
          </button>
          <button className="chip -ml-0.5 rounded-l-none" aria-pressed={mode === 'register'} onClick={() => { setMode('register'); setError('') }}>
            Soy nuevo
          </button>
        </div>

        <form onSubmit={submit} className="mt-5">
          {mode === 'register' && (
            <>
              <label className="block font-semibold" htmlFor="biz">Nombre del negocio</label>
              <input id="biz" className="field mb-4 mt-1" value={businessName} onChange={(e) => setBusinessName(e.target.value)} required minLength={2} maxLength={60} autoComplete="organization" />
              <label className="block font-semibold" htmlFor="name">Tu nombre</label>
              <input id="name" className="field mb-4 mt-1" value={name} onChange={(e) => setName(e.target.value)} required maxLength={60} autoComplete="name" />
            </>
          )}
          <label className="block font-semibold" htmlFor="email">Correo electrónico</label>
          <input id="email" className="field mb-4 mt-1" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" />
          <label className="block font-semibold" htmlFor="password">Contraseña</label>
          <input
            id="password"
            className="field mt-1"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
            minLength={mode === 'register' ? 8 : undefined}
            autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
            aria-describedby={mode === 'register' ? 'pw-help' : undefined}
          />
          {mode === 'register' && <p id="pw-help" className="mt-1 text-sm text-muted">Mínimo 8 caracteres.</p>}

          {error && (
            <p role="alert" className="mt-4 rounded-lg bg-late p-3 font-semibold text-paper">
              {error}
            </p>
          )}
          <button disabled={busy} className="btn btn-primary mt-5 w-full text-lg">
            {mode === 'login' ? 'Entrar' : 'Crear negocio'}
          </button>
        </form>

        {DEMO && (
          <section className="panel mt-8 p-4" aria-labelledby="demo">
            <h2 id="demo" className="font-bold">Cuentas de prueba</h2>
            <p className="text-sm text-muted">Solo en desarrollo. Contraseña: demo1234</p>
            <div className="mt-3 flex flex-wrap">
              {DEMO_ACCOUNTS.map(([mail, label]) => (
                <button key={mail} type="button" disabled={busy} onClick={() => void submit(undefined, { email: mail, password: 'demo1234' })} className="chip mb-2 mr-2 text-sm">
                  {label}
                </button>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  )
}
