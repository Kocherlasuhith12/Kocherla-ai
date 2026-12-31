import { useState } from 'react'
import { api } from '../lib/api'
import { useT } from '../lib/i18n'
import type { SecurityStatus } from '../lib/security'
import { Glass } from './Glass'

/** Cards for new security alerts, on every page. "OK" marks them as seen; the Security page keeps them all. */
export function SecurityAlert({ status, onSeen, onOpen }: { status: SecurityStatus | null; onSeen: () => void; onOpen: () => void }) {
  const L = useT()
  const [hidden, setHidden] = useState(0) // the newest alert that was closed here, until the next poll knows it too
  const events = (status?.show_alerts ? status.unseen : []).filter((e) => e.id > hidden)
  if (!events.length) return null
  const newest = events[0]
  const more = events.length - 1
  const warning = events.some((e) => e.severity === 'warning')
  const seen = () => {
    setHidden(Math.max(...events.map((e) => e.id)))
    void api.post('/api/security/events/seen').then(onSeen, () => setHidden(0))
  }
  return (
    <Glass role="alert" className="glass-alert fade-up pointer-events-auto rounded-[26px] p-4">
      <p className={`text-sm font-semibold ${warning ? 'text-kumkum' : 'text-saffron'}`}>{warning ? L('Security alert') : L('Security notice')}</p>
      <p className="mt-0.5 break-words text-sm text-muted">{newest.text}.</p>
      {more > 0 && <p className="mt-1 text-xs text-subtle">{L('and {n} more', { n: more })}</p>}
      <div className="mt-3 flex gap-2">
        <button className="btn-primary !px-3 !py-1 text-xs" onClick={seen}>
          {L('OK')}
        </button>
        <button className="btn-ghost !px-3 !py-1 text-xs" onClick={onOpen}>
          {L('Show details')}
        </button>
      </div>
    </Glass>
  )
}
