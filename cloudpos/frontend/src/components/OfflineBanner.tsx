export default function OfflineBanner({ online }: { online: boolean }) {
  if (online) return null
  return (
    <div role="status" className="offline-banner">
      Sin conexión con el servidor. Reconectando…
    </div>
  )
}
