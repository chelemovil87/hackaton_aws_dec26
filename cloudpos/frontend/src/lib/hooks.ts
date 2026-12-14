import { useEffect, useState } from 'react'

/** Devuelve la hora actual y se actualiza cada `ms` milisegundos. */
export function useNow(ms = 1000) {
  const [now, setNow] = useState(Date.now())
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), ms)
    return () => clearInterval(id)
  }, [ms])
  return now
}

/** Título de la pestaña distinto en cada pantalla (WCAG 2.4.2). */
export function useTitle(title: string) {
  useEffect(() => {
    document.title = title
  }, [title])
}
