import { useEffect, useState } from 'react'
import { api, fmtTime, type Memory } from '../lib/api'
import { Empty, ErrorText, Section } from '../components/ui'

export function MemoryPage({ onChange }: { onChange: () => void }) {
  const [data, setData] = useState<{ enabled: boolean; items: Memory[] } | null>(null)
  const [text, setText] = useState('')
  const [category, setCategory] = useState<'fact' | 'preference'>('fact')
  const [editing, setEditing] = useState<{ id: string; text: string } | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const load = () => api.get<{ enabled: boolean; items: Memory[] }>('/api/memory').then(setData).catch((e) => setErr(e.message))
  useEffect(() => {
    void load()
  }, [])
  const run = async (fn: () => Promise<unknown>) => {
    setErr(null)
    try {
      await fn()
      await load()
      onChange()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }
  return (
    <Section
      title="Personal memory"
      subtitle="Facts and preferences KOCHERLA uses to personalise answers. Stored only on this device. Say “remember that …” or add them here."
      action={
        data && (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="accent-teal" checked={data.enabled} onChange={(e) => run(() => api.put('/api/memory-settings', { enabled: e.target.checked }))} />
            Memory {data.enabled ? 'on' : 'off'}
          </label>
        )
      }
    >
      <ErrorText error={err} />
      <form
        className="mb-4 flex flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (text.trim()) void run(async () => { await api.post('/api/memory', { text, category }); setText('') })
        }}
      >
        <input className="input flex-1" placeholder="e.g. I prefer answers in Telugu" value={text} onChange={(e) => setText(e.target.value)} aria-label="New memory" />
        <select className="input !w-auto" value={category} onChange={(e) => setCategory(e.target.value as 'fact' | 'preference')} aria-label="Category">
          <option value="fact">Fact</option>
          <option value="preference">Preference (always used)</option>
        </select>
        <button className="btn-primary" disabled={!text.trim()}>
          Add
        </button>
      </form>
      {!data ? (
        <Empty>Loading…</Empty>
      ) : data.items.length === 0 ? (
        <Empty>No memories yet.</Empty>
      ) : (
        <ul className="divide-y divide-white/5">
          {data.items.map((m) => (
            <li key={m.id} className="flex items-start gap-3 py-2.5">
              <span className={`chip mt-0.5 ${m.category === 'preference' ? 'border-saffron/40 text-saffron' : ''}`}>{m.category}</span>
              <div className="min-w-0 flex-1">
                {editing?.id === m.id ? (
                  <input
                    className="input"
                    autoFocus
                    value={editing.text}
                    onChange={(e) => setEditing({ id: m.id, text: e.target.value })}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') void run(async () => { await api.put(`/api/memory/${m.id}`, { text: editing.text }); setEditing(null) })
                      if (e.key === 'Escape') setEditing(null)
                    }}
                    aria-label="Edit memory"
                  />
                ) : (
                  <p className="indic text-sm">{m.text}</p>
                )}
                <p className="text-[11px] text-slate-500">
                  {m.source} · {fmtTime(m.updated_at)}
                </p>
              </div>
              <button className="btn-ghost !px-2 !py-1 text-xs" onClick={() => setEditing({ id: m.id, text: m.text })}>
                Edit
              </button>
              <button className="btn-danger !px-2 !py-1 text-xs" onClick={() => run(() => api.del(`/api/memory/${m.id}`))}>
                Delete
              </button>
            </li>
          ))}
        </ul>
      )}
    </Section>
  )
}

interface Conv {
  id: string
  title: string
  updated_at: number
}
interface Msg {
  id: string
  role: string
  content: string
  language: string | null
  created_at: number
}

export function Conversations() {
  const [q, setQ] = useState('')
  const [list, setList] = useState<Conv[] | null>(null)
  const [open, setOpen] = useState<{ id: string; msgs: Msg[] } | null>(null)
  const load = () => api.get<Conv[]>(`/api/conversations${q ? `?q=${encodeURIComponent(q)}` : ''}`).then(setList)
  useEffect(() => {
    const id = setTimeout(load, 250)
    return () => clearTimeout(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q])
  return (
    <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
      <Section title="Voice conversations" subtitle="Text chats and documents live in the Open WebUI workbench.">
        <input className="input mb-3" placeholder="Search…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search conversations" />
        {!list ? (
          <Empty>Loading…</Empty>
        ) : list.length === 0 ? (
          <Empty>No conversations.</Empty>
        ) : (
          <ul className="space-y-1">
            {list.map((c) => (
              <li key={c.id}>
                <button
                  className={`w-full rounded-lg px-2 py-1.5 text-left text-sm hover:bg-white/5 ${open?.id === c.id ? 'bg-white/[0.07]' : ''}`}
                  onClick={async () => setOpen({ id: c.id, msgs: await api.get<Msg[]>(`/api/conversations/${c.id}`) })}
                >
                  <span className="indic line-clamp-1">{c.title}</span>
                  <span className="text-[11px] text-slate-500">{fmtTime(c.updated_at)}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <Section
        title="Transcript"
        action={
          open && (
            <button
              className="btn-danger text-xs"
              onClick={async () => {
                if (!confirm('Delete this conversation?')) return
                await api.del(`/api/conversations/${open.id}`)
                setOpen(null)
                void load()
              }}
            >
              Delete
            </button>
          )
        }
      >
        {!open ? (
          <Empty>Select a conversation.</Empty>
        ) : (
          <div className="space-y-2">
            {open.msgs.map((m) => (
              <div key={m.id} className={`indic rounded-xl px-3 py-2 text-sm ${m.role === 'user' ? 'bg-teal/10' : 'bg-white/[0.04]'}`} lang={m.language ?? undefined}>
                <span className="label mr-2">{m.role}</span>
                {m.content}
              </div>
            ))}
          </div>
        )}
      </Section>
    </div>
  )
}
