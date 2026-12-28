import { useEffect, useMemo, useState } from 'react'
import { api, type Note } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import { Empty, ErrorText, Section } from '../components/ui'

type Draft = { id: string | null; title: string; body: string }

/** Notes KOCHERLA saves when you say "take a note: …", plus ones you write here. */
export function NotesPage() {
  const L = useT()
  const f = useFmt()
  const [notes, setNotes] = useState<Note[] | null>(null)
  const [q, setQ] = useState('')
  const [draft, setDraft] = useState<Draft | null>(null)
  const [saved, setSaved] = useState<Draft | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [status, setStatus] = useState<string | null>(null)

  const load = () => api.get<Note[]>('/api/notes').then(setNotes).catch((e) => setErr(e.message))
  useEffect(() => {
    void load()
    window.addEventListener('focus', load)
    return () => window.removeEventListener('focus', load)
  }, [])

  const dirty = !!draft && (draft.title !== saved?.title || draft.body !== saved?.body)
  const shown = useMemo(() => {
    const s = q.trim().toLowerCase()
    return (notes ?? []).filter((n) => !s || n.title.toLowerCase().includes(s) || n.body.toLowerCase().includes(s))
  }, [notes, q])

  const open = (d: Draft) => {
    if (dirty && !confirm(L('Discard your unsaved changes?'))) return
    setDraft(d)
    setSaved(d)
    setErr(null)
    setStatus(null)
  }

  const save = async () => {
    if (!draft || !dirty) return
    setErr(null)
    try {
      const n = draft.id
        ? await api.patch<Note>(`/api/notes/${draft.id}`, { title: draft.title, body: draft.body })
        : await api.post<Note>('/api/notes', { title: draft.title, body: draft.body })
      const d = { id: n.id, title: n.title, body: n.body }
      setDraft(d)
      setSaved(d)
      setStatus(L('Saved'))
      await load()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }

  const remove = async () => {
    if (!draft) return
    if (!draft.id) return setDraft(null)
    if (!confirm(L('Delete the note “{title}”?', { title: draft.title || L('Untitled') }))) return
    try {
      await api.del(`/api/notes/${draft.id}`)
      setDraft(null)
      setSaved(null)
      await load()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <Section
        title={L('Notes')}
        subtitle={L('Stored only on this device.')}
        action={
          <button className="btn-primary shrink-0 !px-3 !py-1.5 text-xs" onClick={() => open({ id: null, title: '', body: '' })}>
            {L('New note')}
          </button>
        }
      >
        <input className="input mb-3" placeholder={L('Search notes…')} value={q} onChange={(e) => setQ(e.target.value)} aria-label={L('Search notes')} />
        {!notes ? (
          <Empty>{L('Loading…')}</Empty>
        ) : shown.length === 0 ? (
          <Empty>{q ? L('No notes match.') : L('No notes yet. Press New note, or say “take a note: buy milk”.')}</Empty>
        ) : (
          <ul className="space-y-1">
            {shown.map((n) => (
              <li key={n.id}>
                <button
                  className={`w-full rounded-lg px-2.5 py-2 text-left transition hover:bg-contrast/5 ${draft?.id === n.id ? 'bg-contrast/[0.07]' : ''}`}
                  onClick={() => open({ id: n.id, title: n.title, body: n.body })}
                >
                  <span className="indic line-clamp-1 text-sm font-medium text-fg">{n.title || L('Untitled')}</span>
                  {n.body && n.body !== n.title && <span className="indic line-clamp-2 text-xs text-muted">{n.body}</span>}
                  <span className="text-[11px] text-subtle">{f.ago(n.updated_at ?? n.created_at)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section
        title={draft ? (draft.id ? L('Edit note') : L('New note')) : L('Note')}
        action={
          draft && (
            <div className="flex shrink-0 items-center gap-2">
              {status && !dirty && <span className="text-xs text-teal">{status}</span>}
              {dirty && <span className="text-xs text-saffron">{L('Not saved')}</span>}
              <button className="btn-danger !px-3 !py-1.5 text-xs" onClick={remove}>
                {draft.id ? L('Delete') : L('Discard')}
              </button>
              <button className="btn-primary !px-3 !py-1.5 text-xs" onClick={save} disabled={!dirty || (!draft.title.trim() && !draft.body.trim())}>
                {L('Save')}
              </button>
            </div>
          )
        }
      >
        <ErrorText error={err} />
        {!draft ? (
          <Empty>{L('Select a note, or press New note.')}</Empty>
        ) : (
          <div
            className="space-y-3"
            onKeyDown={(e) => {
              if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
                e.preventDefault()
                void save()
              }
            }}
          >
            <input
              className="input indic !text-base font-medium"
              placeholder={L('Title')}
              maxLength={200}
              autoFocus={!draft.id}
              value={draft.title}
              onChange={(e) => setDraft({ ...draft, title: e.target.value })}
              aria-label={L('Title')}
            />
            <textarea
              className="input indic min-h-[50vh] resize-y leading-relaxed"
              placeholder={L('Write your note…')}
              maxLength={20000}
              value={draft.body}
              onChange={(e) => setDraft({ ...draft, body: e.target.value })}
              aria-label={L('Note text')}
            />
            <p className="text-[11px] text-subtle">{L('Ctrl+S saves. By voice, in any of the three languages: “take a note: call the bank tomorrow”, “రేపు బ్యాంక్‌కి వెళ్ళాలి అని నోట్ రాసుకో”, “एक नोट लिखो: कल बैंक जाना है”.')}</p>
          </div>
        )}
      </Section>
    </div>
  )
}
