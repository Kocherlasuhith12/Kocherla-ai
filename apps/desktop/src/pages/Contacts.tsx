import { useEffect, useState } from 'react'
import { api, type Contact } from '../lib/api'
import { useT } from '../lib/i18n'
import { Empty, ErrorText, Section } from '../components/ui'

type Draft = { name: string; phone: string; aliases: string; email: string }
const blank: Draft = { name: '', phone: '', aliases: '', email: '' }

/** People KOCHERLA can message on WhatsApp. Stored only on this device. */
export function ContactsPage() {
  const L = useT()
  const [contacts, setContacts] = useState<Contact[] | null>(null)
  const [draft, setDraft] = useState<Draft>(blank)
  const [editing, setEditing] = useState<(Draft & { id: string }) | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const load = () => api.get<Contact[]>('/api/contacts').then(setContacts).catch((e) => setErr(e.message))
  useEffect(() => {
    void load()
    // contacts saved by voice while this page is open show up when the window regains focus
    const onFocus = () => void load()
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [])

  const run = async (fn: () => Promise<unknown>) => {
    setErr(null)
    try {
      await fn()
      await load()
      return true
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
      return false
    }
  }

  const fields = (d: Draft, set: (d: Draft) => void, label: string) => (
    <div className="grid gap-2 sm:grid-cols-[1fr_1fr]">
      <input className="input indic" placeholder={L('Name, e.g. Amma')} maxLength={60} value={d.name} onChange={(e) => set({ ...d, name: e.target.value })} aria-label={`${label}: ${L('Name')}`} />
      <input className="input font-mono" placeholder={L('Phone, e.g. 98765 43210')} inputMode="tel" maxLength={20} value={d.phone} onChange={(e) => set({ ...d, phone: e.target.value })} aria-label={`${label}: ${L('Phone number')}`} />
      <input
        className="input indic sm:col-span-2"
        placeholder={L('Other names you call them, comma-separated: అమ్మ, अम्मा, Mom')}
        maxLength={300}
        value={d.aliases}
        onChange={(e) => set({ ...d, aliases: e.target.value })}
        aria-label={`${label}: ${L('Other names')}`}
      />
      <input
        className="input font-mono sm:col-span-2"
        placeholder={L('Email, for email drafts (optional)')}
        type="email"
        maxLength={254}
        value={d.email}
        onChange={(e) => set({ ...d, email: e.target.value })}
        aria-label={`${label}: ${L('Email')}`}
      />
    </div>
  )

  const row = (c: Contact) =>
    editing?.id === c.id ? (
      <li key={c.id} className="space-y-2 rounded-xl bg-contrast/[0.03] px-2 py-3">
        {fields(editing, (d) => setEditing({ ...d, id: c.id }), L('Edit'))}
        <div className="flex justify-end gap-2">
          <button className="btn-ghost text-xs" onClick={() => setEditing(null)}>
            {L('Cancel')}
          </button>
          <button
            className="btn-primary text-xs"
            disabled={!editing.name.trim() || (!editing.phone.trim() && !editing.email.trim())}
            onClick={() =>
              run(async () => {
                await api.patch(`/api/contacts/${c.id}`, { name: editing.name, phone: editing.phone, aliases: editing.aliases, email: editing.email })
                setEditing(null)
              })
            }
          >
            {L('Save')}
          </button>
        </div>
      </li>
    ) : (
      <li key={c.id} className="group flex items-center gap-3 rounded-xl px-2 py-2.5 transition hover:bg-contrast/[0.03]">
        <span className="grid size-8 shrink-0 place-items-center rounded-full bg-teal/15 text-sm font-medium text-teal indic" aria-hidden>
          {[...c.name][0]?.toUpperCase()}
        </span>
        <div className="min-w-0 flex-1">
          <p className="indic text-sm text-fg">
            {c.name}
            {c.aliases && <span className="indic text-muted"> · {c.aliases}</span>}
          </p>
          <p className="font-mono text-[11px] text-subtle">
            {[c.phone && fmtPhone(c.phone), c.email].filter(Boolean).join(' · ')}
          </p>
        </div>
        <div className="flex shrink-0 gap-1 opacity-0 transition group-focus-within:opacity-100 group-hover:opacity-100">
          <button className="btn-ghost !px-2 !py-1 text-xs" onClick={() => setEditing({ id: c.id, name: c.name, phone: c.phone ? `+${c.phone}` : '', aliases: c.aliases, email: c.email ?? '' })}>
            {L('Edit')}
          </button>
          <button className="btn-danger !px-2 !py-1 text-xs" onClick={() => confirm(L('Delete {name}?', { name: c.name })) && run(() => api.del(`/api/contacts/${c.id}`))}>
            {L('Delete')}
          </button>
        </div>
      </li>
    )

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <Section
        title={L('Contacts')}
        subtitle={L('People KOCHERLA can message on WhatsApp. Stored only on this device; WhatsApp’s own contacts can’t be read by other apps.')}
        action={contacts && <span className="chip shrink-0">{L('{n} saved', { n: contacts.length })}</span>}
      >
        <ErrorText error={err} />
        <form
          className="mb-4 space-y-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (draft.name.trim() && (draft.phone.trim() || draft.email.trim())) void run(() => api.post('/api/contacts', draft)).then((ok) => ok && setDraft(blank))
          }}
        >
          {fields(draft, setDraft, L('New contact'))}
          <div className="flex items-center justify-between gap-2">
            <p className="indic text-[11px] text-subtle">{L('A 10-digit number gets +91. For other countries, start with + and the country code.')}</p>
            <button className="btn-primary shrink-0" disabled={!draft.name.trim() || (!draft.phone.trim() && !draft.email.trim())}>
              {L('Add contact')}
            </button>
          </div>
        </form>
        {!contacts ? (
          <Empty>{L('Loading…')}</Empty>
        ) : contacts.length === 0 ? (
          <Empty>{L('No contacts yet. Add one above, or say “save Amma’s number 98765 43210”.')}</Empty>
        ) : (
          <ul>{contacts.map(row)}</ul>
        )}
      </Section>

      <Section title={L('Say it')} subtitle={L('WhatsApp messages work by voice in all three languages.')}>
        <dl className="space-y-3 text-sm">
          {TIPS.map(([what, examples]) => (
            <div key={what}>
              <dt className="label mb-1">{L(what)}</dt>
              {examples.map((x) => (
                <dd key={x} className="indic text-muted">
                  “{x}”
                </dd>
              ))}
            </div>
          ))}
        </dl>
        <p className="indic mt-4 text-[11px] text-subtle">
          {L('KOCHERLA always reads the message back and sends only after you say yes. It uses your own WhatsApp app, which must be signed in. It can check that the message left the typing box, not that it was delivered.')}
        </p>
      </Section>
    </div>
  )
}

const TIPS: [string, string[]][] = [
  ['Send', ['send a WhatsApp to Amma: I’ll be late', 'అమ్మకి వాట్సాప్‌లో నేను లేట్ అవుతాను అని పంపు', 'मम्मी को व्हाट्सएप पर भेजो कि मैं लेट हो जाऊँगा']],
  ['Save a number', ['save Amma’s number 98765 43210', 'అమ్మ నంబర్ 9876543210 సేవ్ చేయి', 'राजू का नंबर 9876543210 सेव करो']],
]

function fmtPhone(p: string) {
  return p.startsWith('91') && p.length === 12 ? `+91 ${p.slice(2, 7)} ${p.slice(7)}` : `+${p}`
}
