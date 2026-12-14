import { useSyncExternalStore } from 'react'

let message: string | null = null
let timer: ReturnType<typeof setTimeout> | undefined
const listeners = new Set<() => void>()
const emit = () => listeners.forEach((l) => l())

export function notifyError(text: string) {
  message = text
  emit()
  clearTimeout(timer)
  timer = setTimeout(() => {
    message = null
    emit()
  }, 5000)
}

export const useToast = () =>
  useSyncExternalStore(
    (l) => {
      listeners.add(l)
      return () => listeners.delete(l)
    },
    () => message,
  )

/** Lanza una acción sin esperar y muestra el error si falla. */
export function safe(promise: Promise<unknown>) {
  promise.catch((e) => notifyError(e instanceof Error ? e.message : 'Algo ha fallado'))
}
