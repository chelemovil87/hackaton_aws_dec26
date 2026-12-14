import { Link } from 'react-router-dom'
import { clock } from '../lib/format'
import { useNow } from '../lib/hooks'

export default function TvHeader({ tenant, title, count }: { tenant: string; title: string; count?: string }) {
  const now = useNow(10_000)
  return (
    <header className="tv-head">
      <h1>{title}</h1>
      <span className="tv-head-tenant">{tenant}</span>
      {count && <span className="tv-head-count">{count}</span>}
      <span className="tv-head-clock tv-num">{clock(now)}</span>
      <Link to="/" className="tv-head-home">
        Inicio
      </Link>
    </header>
  )
}
