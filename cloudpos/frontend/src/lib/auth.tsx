import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { api, getToken, setToken, setUnauthorizedHandler } from './api'
import type { Membership, User } from './types'

interface Me {
  user: User
  memberships: Membership[]
}
interface AuthResponse extends Me {
  token: string
}

interface AuthState {
  user: User | null
  memberships: Membership[]
  ready: boolean
  login: (email: string, password: string) => Promise<void>
  register: (input: { businessName: string; name: string; email: string; password: string }) => Promise<void>
  logout: () => void
}

const Ctx = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null)
  const [ready, setReady] = useState(() => !getToken())

  const logout = useCallback(() => {
    setToken(null)
    setMe(null)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(logout)
    return () => setUnauthorizedHandler(null)
  }, [logout])

  useEffect(() => {
    if (!getToken()) return
    api<Me>('/api/auth/me')
      .then(setMe)
      .catch(() => setToken(null))
      .finally(() => setReady(true))
  }, [])

  const accept = useCallback((r: AuthResponse) => {
    setToken(r.token)
    setMe({ user: r.user, memberships: r.memberships })
  }, [])

  const value = useMemo<AuthState>(
    () => ({
      user: me?.user ?? null,
      memberships: me?.memberships ?? [],
      ready,
      logout,
      login: async (email, password) => accept(await api<AuthResponse>('/api/auth/login', { method: 'POST', body: { email, password } })),
      register: async (input) => accept(await api<AuthResponse>('/api/auth/register', { method: 'POST', body: input })),
    }),
    [me, ready, logout, accept],
  )

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useAuth() {
  const ctx = useContext(Ctx)
  if (!ctx) throw new Error('useAuth debe usarse dentro de AuthProvider')
  return ctx
}
