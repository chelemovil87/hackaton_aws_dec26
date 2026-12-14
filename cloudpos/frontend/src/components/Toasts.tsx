import { useToast } from '../lib/toast'

export default function Toasts() {
  const message = useToast()
  if (!message) return null
  return (
    <div role="alert" className="fixed inset-x-4 bottom-4 z-50 mx-auto max-w-md rounded-xl bg-late p-4 font-semibold text-white shadow-lg">
      {message}
    </div>
  )
}
