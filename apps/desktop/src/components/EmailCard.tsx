import { useState } from 'react'
import { api } from '../lib/api'

// An email that KOCHERLA drafted ("send an email to my boss saying I'm sick"). Every field can be
// edited. Send opens the draft in Gmail in the user's own browser, where they press Send
// themselves: KOCHERLA never sends it and never says it was sent.

export interface EmailDraft {
  to: string
  name: string
  subject: string
  body: string
}

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false)
  return (
    <button
      type="button"
      title={done ? 'Copied' : 'Copy'}
      aria-label="Copy"
      onClick={() =>
        void navigator.clipboard.writeText(text).then(() => {
          setDone(true)
          setTimeout(() => setDone(false), 1500)
        })
      }
      className="grid size-7 shrink-0 place-items-center rounded-md text-muted hover:bg-contrast/10 hover:text-fg"
    >
      {done ? (
        <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="2"><path d="m5 12 5 5 9-10" /></svg>
      ) : (
        <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="currentColor" strokeWidth="1.8">
          <rect x="8" y="8" width="12" height="12" rx="2" />
          <path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" />
        </svg>
      )}
    </button>
  )
}

export function EmailCard({ draft, onClose }: { draft: EmailDraft; onClose: () => void }) {
  const [to, setTo] = useState(draft.to)
  const [subject, setSubject] = useState(draft.subject)
  const [body, setBody] = useState(draft.body)
  const [status, setStatus] = useState<{ ok: boolean; text: string } | null>(null)
  const [busy, setBusy] = useState(false)

  const send = async () => {
    setBusy(true)
    setStatus(null)
    try {
      const r = await api.post<{ verified: boolean; verification: string }>('/api/email/compose', { to, subject, body })
      setStatus({
        ok: true,
        text: r.verified ? 'Opened in Gmail. Check it and press Send there.' : `Gmail may not have opened: ${r.verification}.`,
      })
    } catch (e) {
      setStatus({ ok: false, text: e instanceof Error ? e.message : String(e) })
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="overflow-hidden rounded-2xl border border-line bg-raised text-left">
      <div className="flex items-center gap-2 bg-contrast/[0.08] px-4 py-2.5">
        <svg viewBox="0 0 24 24" className="size-5 text-kumkum" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden>
          <rect x="3" y="5" width="18" height="14" rx="2" />
          <path d="m3 7 9 6 9-6" />
        </svg>
        <span className="flex-1 text-[15px] font-medium">New message</span>
        <button onClick={onClose} aria-label="Close draft" className="grid size-7 place-items-center rounded-full bg-contrast/10 text-muted hover:text-fg">
          <svg viewBox="0 0 24 24" className="size-3.5" fill="none" stroke="currentColor" strokeWidth="2.2"><path d="M6 6l12 12M18 6 6 18" /></svg>
        </button>
      </div>

      <label className="flex items-center gap-3 border-b border-line px-4 py-2">
        <span className="text-sm text-muted">To</span>
        {to && /^\S+@\S+$/.test(to) && to === draft.to ? (
          <span className="inline-flex items-center gap-1.5 rounded-full bg-contrast/10 px-3 py-1 text-sm">
            {to}
            <button type="button" aria-label="Change address" onClick={() => setTo('')} className="text-muted hover:text-fg">×</button>
          </span>
        ) : (
          <input
            value={to}
            onChange={(e) => setTo(e.target.value)}
            placeholder={`${draft.name}'s email address`}
            type="email"
            autoFocus={!draft.to}
            className="min-w-0 flex-1 bg-transparent py-1 text-sm text-fg outline-none placeholder:text-subtle"
          />
        )}
      </label>

      <div className="flex items-center gap-2 border-b border-line px-4 py-1.5">
        <input
          value={subject}
          onChange={(e) => setSubject(e.target.value)}
          placeholder="Subject"
          aria-label="Subject"
          className="min-w-0 flex-1 bg-transparent py-1 text-[15px] text-fg outline-none placeholder:text-subtle"
        />
        <CopyButton text={subject} />
      </div>

      <div className="relative px-4 pb-3 pt-2">
        <textarea
          value={body}
          onChange={(e) => setBody(e.target.value)}
          aria-label="Message"
          rows={Math.min(10, Math.max(4, body.split('\n').length + 1))}
          className="w-full resize-none bg-transparent pr-8 text-[15px] leading-relaxed text-fg outline-none"
        />
        <span className="absolute right-3 top-2">
          <CopyButton text={body} />
        </span>
        <div className="mt-2 flex items-center justify-end gap-3">
          {status && <p className={`flex-1 text-xs ${status.ok ? 'text-teal' : 'text-kumkum'}`}>{status.text}</p>}
          <button
            onClick={() => void send()}
            disabled={busy || !body.trim()}
            title="Opens this draft in Gmail; you press Send there"
            className="rounded-full bg-teal px-5 py-2 text-sm font-semibold text-canvas transition hover:opacity-90 disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </div>
    </div>
  )
}
