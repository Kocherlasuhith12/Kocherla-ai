import { useEffect, useRef, useState } from 'react'
import { api, type Task } from '../lib/api'
import { Empty, ErrorText, Section } from '../components/ui'

/** Local to-do list: the same tasks KOCHERLA reads and changes by voice. */
export function TasksPage() {
  const [tasks, setTasks] = useState<Task[] | null>(null)
  const [text, setText] = useState('')
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null)
  const [showDone, setShowDone] = useState(true)
  const [err, setErr] = useState<string | null>(null)
  const input = useRef<HTMLInputElement>(null)

  const load = () => api.get<Task[]>('/api/tasks?include_done=true').then(setTasks).catch((e) => setErr(e.message))
  useEffect(() => {
    void load()
    // tasks added by voice while this page is open show up when the window regains focus
    const onFocus = () => void load()
    window.addEventListener('focus', onFocus)
    return () => window.removeEventListener('focus', onFocus)
  }, [])

  const run = async (fn: () => Promise<unknown>) => {
    setErr(null)
    try {
      await fn()
      await load()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }

  const open = tasks?.filter((t) => !t.done) ?? []
  const done = (tasks?.filter((t) => t.done) ?? []).sort((a, b) => (b.done_at ?? 0) - (a.done_at ?? 0))

  const saveEdit = () => {
    if (!editing) return
    const t = tasks?.find((x) => x.id === editing.id)
    if (!editing.text.trim() || editing.text.trim() === t?.text) return setEditing(null)
    void run(async () => {
      await api.patch(`/api/tasks/${editing.id}`, { text: editing.text })
      setEditing(null)
    })
  }

  const row = (t: Task, n?: number) => (
    <li key={t.id} className="group flex items-center gap-3 rounded-xl px-2 py-2.5 transition hover:bg-contrast/[0.03]">
      <button
        className={`grid size-5 shrink-0 place-items-center rounded-full border transition ${
          t.done ? 'border-teal bg-teal text-canvas' : 'border-subtle/70 hover:border-teal hover:bg-teal/10'
        }`}
        onClick={() => run(() => api.patch(`/api/tasks/${t.id}`, { done: !t.done }))}
        aria-label={t.done ? `Mark “${t.text}” as not done` : `Mark “${t.text}” as done`}
        title={t.done ? 'Mark as not done' : 'Mark as done'}
      >
        {!!t.done && (
          <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            <path d="M5 12.5l4.5 4.5L19 7.5" />
          </svg>
        )}
      </button>
      {n !== undefined && (
        <span className="w-5 shrink-0 text-right font-mono text-xs tabular-nums text-subtle" title={`Say “task ${n} done”`}>
          {n}
        </span>
      )}
      <div className="min-w-0 flex-1">
        {editing?.id === t.id ? (
          <input
            className="input !py-1.5"
            autoFocus
            maxLength={300}
            value={editing.text}
            onChange={(e) => setEditing({ id: t.id, text: e.target.value })}
            onBlur={saveEdit}
            onKeyDown={(e) => {
              if (e.key === 'Enter') saveEdit()
              if (e.key === 'Escape') setEditing(null)
            }}
            aria-label="Edit task"
          />
        ) : (
          <p
            className={`indic text-sm ${t.done ? 'text-subtle line-through decoration-subtle/60' : 'text-fg'}`}
            onDoubleClick={() => !t.done && setEditing({ id: t.id, text: t.text })}
          >
            {t.text}
          </p>
        )}
        <p className="text-[11px] text-subtle">
          {t.done && t.done_at ? `Done ${ago(t.done_at)}` : `Added ${ago(t.created_at)}`}
        </p>
      </div>
      <div className="flex shrink-0 gap-1 opacity-0 transition group-focus-within:opacity-100 group-hover:opacity-100">
        {!t.done && (
          <button className="btn-ghost !px-2 !py-1 text-xs" onClick={() => setEditing({ id: t.id, text: t.text })}>
            Edit
          </button>
        )}
        <button
          className="btn-danger !px-2 !py-1 text-xs"
          onClick={() => confirm(`Delete “${t.text}”?`) && run(() => api.del(`/api/tasks/${t.id}`))}
        >
          Delete
        </button>
      </div>
    </li>
  )

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <div className="space-y-4">
        <Section
          title="To-do"
          subtitle="Stored only on this device. The numbers match what you can say: “task 2 done”."
          action={tasks && <span className="chip shrink-0">{open.length} open · {done.length} done</span>}
        >
          <ErrorText error={err} />
          <form
            className="mb-3 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              if (text.trim())
                void run(async () => {
                  await api.post('/api/tasks', { text })
                  setText('')
                  input.current?.focus()
                })
            }}
          >
            <input ref={input} className="input flex-1" placeholder="Add a task…" maxLength={300} value={text} onChange={(e) => setText(e.target.value)} aria-label="New task" />
            <button className="btn-primary" disabled={!text.trim()}>
              Add
            </button>
          </form>
          {!tasks ? <Empty>Loading…</Empty> : open.length === 0 ? <Empty>Nothing to do. Add a task above, or say “add buy milk to my tasks”.</Empty> : <ul>{open.map((t, i) => row(t, i + 1))}</ul>}
        </Section>

        {done.length > 0 && (
          <Section
            title={`Completed (${done.length})`}
            action={
              <div className="flex shrink-0 gap-2">
                <button className="btn-ghost text-xs" onClick={() => setShowDone((s) => !s)} aria-expanded={showDone}>
                  {showDone ? 'Hide' : 'Show'}
                </button>
                <button
                  className="btn-danger text-xs"
                  onClick={() =>
                    confirm(`Delete all ${done.length} completed tasks?`) && run(() => Promise.all(done.map((t) => api.del(`/api/tasks/${t.id}`))))
                  }
                >
                  Clear completed
                </button>
              </div>
            }
          >
            {showDone && <ul>{done.map((t) => row(t))}</ul>}
          </Section>
        )}
      </div>

      <Section title="Say it" subtitle="Tasks work by voice in all three languages.">
        <dl className="space-y-3 text-sm">
          {TIPS.map(([what, examples]) => (
            <div key={what}>
              <dt className="label mb-1">{what}</dt>
              {examples.map((x) => (
                <dd key={x} className="indic text-muted">
                  “{x}”
                </dd>
              ))}
            </div>
          ))}
        </dl>
        <p className="mt-4 text-[11px] text-subtle">Deleting by voice always asks first. Double-click a task to edit it.</p>
      </Section>
    </div>
  )
}

const TIPS: [string, string[]][] = [
  ['Add', ['add buy milk to my tasks', 'పాలు కొనాలి టాస్క్‌లో యాడ్ చేయి', 'दूध लाना टास्क में जोड़ो']],
  ['List', ['what are my tasks', 'నా టాస్క్‌లు ఏంటి', 'मेरे टास्क क्या हैं']],
  ['Done', ['mark buy milk as done', 'task 2 done', 'buy milk task ayipoyindi']],
  ['Delete', ['delete task call mom']],
]

function ago(ts: number) {
  const s = Date.now() / 1000 - ts
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`
  if (s < 7 * 86400) return `${Math.floor(s / 86400)} d ago`
  return new Date(ts * 1000).toLocaleDateString()
}
