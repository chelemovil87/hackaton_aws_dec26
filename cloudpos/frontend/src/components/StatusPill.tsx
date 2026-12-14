import { STATUS_LABEL, type Status } from '../lib/types'

const STYLE: Record<Status, string> = {
  received: 'bg-straw text-ink',
  preparing: 'bg-brand text-paper',
  ready: 'bg-ready text-paper',
  delivered: 'bg-cream text-ink',
}

/** El estado se comunica con texto, no solo con color (WCAG 1.4.1). */
export default function StatusPill({ status }: { status: Status }) {
  return <span className={`rounded-full px-2.5 py-1 text-xs font-bold ${STYLE[status]}`}>{STATUS_LABEL[status]}</span>
}
