import type { Link, Talk } from '../lib/assistant'
import { useT } from '../lib/i18n'

/** The pages behind a reply (news, web search). */
export function Links({ links }: { links: Link[] }) {
  return (
    <ul className="mt-2 space-y-1 border-t border-line pt-2 text-[13px] whitespace-normal">
      {links.map((k) => (
        <li key={k.url} className="flex gap-1.5">
          <span className="text-subtle">↗</span>
          <a className="min-w-0 hover:underline" href={k.url} target="_blank" rel="noreferrer noopener">
            <span className="line-clamp-1">{k.title}</span>
            {k.source && <span className="text-[11px] text-subtle">{k.source}</span>}
          </a>
        </li>
      ))}
    </ul>
  )
}

/** An action that waits for a yes: nothing happens until "Allow". */
export function ConfirmBox({ talk, className = '' }: { talk: Talk; className?: string }) {
  const L = useT()
  if (!talk.pending) return null
  return (
    <div className={`fade-up rounded-2xl border border-fg p-4 text-sm ${className}`} role="alertdialog" aria-label={L('Confirm action')}>
      <p className="font-semibold">{L('Confirmation needed ({risk})', { risk: L(talk.pending.risk) })}</p>
      <p className="mt-1 break-words text-soft">{talk.pending.summary}</p>
      <div className="mt-3 flex gap-2">
        <button type="button" className="btn-primary min-h-11" onClick={() => talk.answer(true)}>
          {L('Allow')}
        </button>
        <button type="button" className="btn-ghost min-h-11" onClick={() => talk.answer(false)}>
          {L('Deny')}
        </button>
      </div>
    </div>
  )
}
