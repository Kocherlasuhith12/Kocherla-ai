import { useEffect, useState } from 'react'
import { api, type Routine, type RoutineStep, type ToolInfo, type ToolResult } from '../lib/api'
import { useT } from '../lib/i18n'
import { Empty, ErrorText, Section } from '../components/ui'

/** Steps a routine can use, with their names in the interface. */
const STEP_NAMES: Record<string, string> = {
  get_time: 'Say the time',
  get_weather: 'Weather',
  news: 'News headlines',
  word_of_day: 'Word of the day',
  volume_set: 'Set volume',
  volume_change: 'Change volume',
  volume_mute: 'Mute or unmute',
  brightness_set: 'Set brightness',
  brightness_change: 'Change brightness',
  media_play: 'Play music',
  media_control: 'Music control',
  youtube_open: 'Open YouTube',
  youtube_play: 'Play on YouTube',
  spotify_open: 'Open Spotify',
  gmail_open: 'Open Gmail',
  open_app: 'Open app',
  close_app: 'Close app',
  set_timer: 'Start a timer',
  set_alarm: 'Set an alarm',
  task_list: 'Read my tasks',
  task_add: 'Add a task',
  system_info: 'System status',
}

const PARAM_NAMES: Record<string, string> = {
  level: 'Level (%)',
  delta: 'Change (+ or −)',
  muted: 'Muted',
  query: 'Search words (empty = anything)',
  shuffle: 'Shuffle',
  action: 'Action',
  app: 'App',
  city: 'City (empty = your saved city)',
  day: 'Day',
  minutes: 'Minutes',
  label: 'Label',
  at: 'Time (HH:MM, 24-hour)',
  text: 'Text',
  topic: 'Topic',
  lang: 'Language',
  browser: 'Browser',
}

type Edit = { orig: string | null; r: Routine; triggers: string }
type RunState = { id: string; pending?: ToolResult; result?: ToolResult; busy?: boolean }

export function RoutinesPage() {
  const L = useT()
  const [routines, setRoutines] = useState<Routine[] | null>(null)
  const [tools, setTools] = useState<ToolInfo[]>([])
  const [apps, setApps] = useState<string[]>([])
  const [edit, setEdit] = useState<Edit | null>(null)
  const [run, setRun] = useState<RunState | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const load = () => api.get<Routine[]>('/api/routines').then(setRoutines).catch((e) => setErr(e.message))
  useEffect(() => {
    void load()
    api
      .get<{ tools: ToolInfo[]; enabled_apps: string[] }>('/api/tools')
      .then((t) => {
        setTools(t.tools)
        setApps(t.enabled_apps)
      })
      .catch(() => {})
  }, [])

  const saveAll = async (list: Routine[]) => {
    setErr(null)
    try {
      setRoutines(await api.put<Routine[]>('/api/routines', list))
      return true
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
      return false
    }
  }

  const stepText = (s: RoutineStep) => {
    if ('say' in s) return `${L('Say')}: “${s.say.en || s.say.te || s.say.hi}”`
    const vals = Object.entries(s.args)
      .filter(([, v]) => v !== '' && v !== false && v != null)
      .map(([k, v]) => (v === true ? L(PARAM_NAMES[k] ?? k) : typeof v === 'string' && ['pause', 'resume', 'next', 'previous', 'stop', 'today', 'tomorrow'].includes(v) ? L(v) : String(v)))
    return `${L(STEP_NAMES[s.tool] ?? s.tool)}${vals.length ? ` · ${vals.join(', ')}` : ''}`
  }

  const start = async (r: Routine) => {
    setRun({ id: r.id, busy: true })
    try {
      const res = await api.post<ToolResult>(`/api/routines/${r.id}/run`)
      setRun(res.status === 'needs_confirmation' ? { id: r.id, pending: res } : { id: r.id, result: res })
    } catch (e) {
      setRun({ id: r.id, result: { status: 'error', error: e instanceof Error ? e.message : String(e) } })
    }
  }

  const answer = async (approve: boolean) => {
    if (!run?.pending?.action_id) return
    const id = run.id
    setRun({ id, busy: true })
    try {
      const res = await api.post<ToolResult>('/api/tools/confirm', { action_id: run.pending.action_id, approve })
      setRun({ id, result: res })
    } catch (e) {
      setRun({ id, result: { status: 'error', error: e instanceof Error ? e.message : String(e) } })
    }
  }

  const saveEdit = async () => {
    if (!edit || !routines) return
    const r: Routine = { ...edit.r, triggers: edit.triggers.split(',').map((x) => x.trim()).filter(Boolean) }
    if (!edit.orig) r.id = uniqueId(r.name, routines)
    const list = edit.orig ? routines.map((x) => (x.id === edit.orig ? r : x)) : [...routines, r]
    if (await saveAll(list)) setEdit(null)
  }

  const card = (r: Routine) => {
    const runHere = run?.id === r.id ? run : null
    const steps = (runHere?.result?.result?.steps ?? null) as (ToolResult & { say?: unknown; skipped?: boolean })[] | null
    return (
      <li key={r.id} className={`rounded-xl border border-line p-4 ${r.enabled ? 'bg-contrast/[0.02]' : 'opacity-60'}`}>
        <div className="flex flex-wrap items-start gap-3">
          <div className="min-w-0 flex-1">
            <p className="indic font-medium text-fg">{r.name}</p>
            <div className="mt-1.5 flex flex-wrap gap-1">
              {r.triggers.map((t) => (
                <span key={t} className="chip indic">
                  “{t}”
                </span>
              ))}
            </div>
          </div>
          <label className="flex shrink-0 items-center gap-2 text-xs text-muted">
            <input type="checkbox" className="accent-teal" checked={r.enabled} onChange={(e) => routines && saveAll(routines.map((x) => (x.id === r.id ? { ...x, enabled: e.target.checked } : x)))} />
            {r.enabled ? L('On') : L('Off')}
          </label>
        </div>
        <ol className="mt-3 space-y-1 text-sm">
          {r.steps.map((s, i) => {
            const st = steps?.[i]
            const mark = !st ? null : 'say' in st ? '✓' : st.status === 'ok' ? '✓' : st.skipped ? '–' : '✗'
            return (
              <li key={i} className="indic flex gap-2 text-muted">
                <span className="w-5 shrink-0 text-right font-mono text-xs tabular-nums text-subtle">{i + 1}.</span>
                <span className="min-w-0 flex-1">
                  {stepText(s)}
                  {'tool' in s && s.optional && <span className="text-subtle"> ({L('skipped if it fails')})</span>}
                </span>
                {mark && (
                  <span className={mark === '✓' ? 'text-teal' : mark === '✗' ? 'text-kumkum' : 'text-subtle'} title={st && 'error' in st ? st.error : undefined}>
                    {mark}
                  </span>
                )}
              </li>
            )
          })}
        </ol>
        {runHere?.pending && (
          <div className="mt-3 rounded-xl border border-saffron/35 bg-saffron/[0.07] p-3 text-sm" role="alertdialog" aria-label={L('Confirm routine')}>
            <p className="font-medium text-saffron">{L('This routine needs your OK')}</p>
            <p className="mt-1 text-fg">{runHere.pending.summary}</p>
            <div className="mt-2 flex gap-2">
              <button className="btn-primary !py-1 text-xs" onClick={() => answer(true)}>
                {L('Allow')}
              </button>
              <button className="btn-ghost !py-1 text-xs" onClick={() => answer(false)}>
                {L('Deny')}
              </button>
            </div>
          </div>
        )}
        {runHere?.result && (
          <p className={`mt-3 text-xs ${runHere.result.status === 'ok' ? 'text-teal' : runHere.result.status === 'declined' ? 'text-muted' : 'text-kumkum'}`} role="status">
            {runHere.result.status === 'declined'
              ? L('Cancelled. Nothing was run.')
              : runHere.result.status === 'error'
                ? runHere.result.error
                : String(runHere.result.verification || runHere.result.status)}
          </p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <button className="btn-primary !px-3 !py-1.5 text-xs" disabled={!r.enabled || runHere?.busy} onClick={() => start(r)}>
            {runHere?.busy ? L('Running…') : L('Run now')}
          </button>
          <button className="btn-ghost !px-3 !py-1.5 text-xs" onClick={() => setEdit({ orig: r.id, r: structuredClone(r), triggers: r.triggers.join(', ') })}>
            {L('Edit')}
          </button>
          <button
            className="btn-danger !px-3 !py-1.5 text-xs"
            onClick={() => routines && confirm(L('Delete the routine “{name}”?', { name: r.name })) && saveAll(routines.filter((x) => x.id !== r.id))}
          >
            {L('Delete')}
          </button>
        </div>
      </li>
    )
  }

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <div className="space-y-4">
        <ErrorText error={err} />
        {edit ? (
          <Editor edit={edit} setEdit={setEdit} tools={tools} apps={apps} onSave={saveEdit} />
        ) : (
          <Section
            title={L('Routines')}
            subtitle={L('One phrase runs several actions. Every step goes through the same permissions, checks and action log as a single command.')}
            action={
              <div className="flex shrink-0 gap-2">
                <button
                  className="btn-ghost text-xs"
                  onClick={() =>
                    confirm(L('Replace all routines with the built-in ones? Your changes will be lost.')) &&
                    api.post<Routine[]>('/api/routines/reset').then(setRoutines, (e) => setErr(e.message))
                  }
                >
                  {L('Reset to built-in')}
                </button>
                <button className="btn-primary text-xs" onClick={() => setEdit({ orig: null, r: { id: '', name: '', enabled: true, triggers: [], steps: [] }, triggers: '' })}>
                  {L('New routine')}
                </button>
              </div>
            }
          >
            {!routines ? <Empty>{L('Loading…')}</Empty> : routines.length === 0 ? <Empty>{L('No routines. Press New routine.')}</Empty> : <ul className="grid gap-3 xl:grid-cols-2">{routines.map(card)}</ul>}
          </Section>
        )}
      </div>

      <Section title={L('Say it')} subtitle={L('Say a routine’s phrase in any of the three languages.')}>
        <dl className="space-y-3 text-sm">
          {[
            ['Good Morning', ['good morning', 'శుభోదయం', 'सुप्रभात']],
            ['Study Mode', ['study mode', 'స్టడీ మోడ్ ఆన్ చేయి', 'पढ़ाई मोड चालू करो']],
            ['Good Night', ['good night', 'గుడ్ నైట్', 'शुभ रात्रि']],
          ].map(([what, ex]) => (
            <div key={what as string}>
              <dt className="label mb-1">{what}</dt>
              {(ex as string[]).map((x) => (
                <dd key={x} className="indic text-muted">
                  “{x}”
                </dd>
              ))}
            </div>
          ))}
        </dl>
        <p className="indic mt-4 text-[11px] text-subtle">{L('If any step opens or closes an app, KOCHERLA asks once before running the routine. Routines cannot run other routines.')}</p>
        <p className="indic mt-2 text-[11px] text-subtle">{L('Run now runs the steps without speaking. Say the routine’s phrase to hear it.')}</p>
      </Section>
    </div>
  )
}

function Editor({ edit, setEdit, tools, apps, onSave }: { edit: Edit; setEdit: (e: Edit | null) => void; tools: ToolInfo[]; apps: string[]; onSave: () => void }) {
  const L = useT()
  const r = edit.r
  const setR = (patch: Partial<Routine>) => setEdit({ ...edit, r: { ...r, ...patch } })
  const setStep = (i: number, s: RoutineStep) => setR({ steps: r.steps.map((x, j) => (j === i ? s : x)) })
  const move = (i: number, d: number) => {
    const steps = [...r.steps]
    ;[steps[i], steps[i + d]] = [steps[i + d], steps[i]]
    setR({ steps })
  }
  const byName = Object.fromEntries(tools.map((t) => [t.name, t]))
  const choices = Object.keys(STEP_NAMES).filter((n) => byName[n])

  const addStep = (what: string) => {
    if (!what) return
    if (what === 'say') return setR({ steps: [...r.steps, { say: { en: '' } }] })
    const t = byName[what]
    const args: Record<string, unknown> = {}
    for (const [k, p] of Object.entries(t.params)) {
      if (!t.required.includes(k) && p.type !== 'boolean') continue
      args[k] = p.enum ? p.enum[0] : p.type === 'boolean' ? false : p.type === 'string' ? '' : (p.minimum ?? 0)
    }
    setR({ steps: [...r.steps, { tool: what, args, optional: false }] })
  }

  const field = (i: number, s: Extract<RoutineStep, { tool: string }>, k: string, p: ToolInfo['params'][string]) => {
    const v = s.args[k]
    const set = (val: unknown) => setStep(i, { ...s, args: { ...s.args, [k]: val } })
    const label = L(PARAM_NAMES[k] ?? k)
    if (p.type === 'boolean')
      return (
        <label key={k} className="flex items-center gap-2 text-xs text-muted">
          <input type="checkbox" className="accent-teal" checked={!!v} onChange={(e) => set(e.target.checked)} />
          {label}
        </label>
      )
    if (p.enum)
      return (
        <label key={k} className="text-xs text-muted">
          {label}
          <select className="input mt-1 !py-1.5" value={String(v ?? p.enum[0])} onChange={(e) => set(e.target.value)}>
            {p.enum.map((o) => (
              <option key={o} value={o}>
                {L(o)}
              </option>
            ))}
          </select>
        </label>
      )
    const num = p.type === 'number' || p.type === 'integer'
    return (
      <label key={k} className="text-xs text-muted">
        {label}
        <input
          className="input indic mt-1 !py-1.5"
          type={num ? 'number' : 'text'}
          min={p.minimum}
          max={p.maximum}
          step={p.type === 'integer' ? 1 : 'any'}
          maxLength={p.maxLength}
          list={k === 'app' ? 'routine-apps' : undefined}
          value={v == null ? '' : String(v)}
          onChange={(e) => {
            const val = e.target.value
            if (!num) return set(val)
            if (val === '') {
              const rest = { ...s.args }
              delete rest[k]
              return setStep(i, { ...s, args: rest })
            }
            set(Number(val))
          }}
        />
      </label>
    )
  }

  return (
    <Section title={edit.orig ? L('Edit routine') : L('New routine')} subtitle={L('Changes are checked when you save: unknown steps or wrong values are refused.')}>
      <datalist id="routine-apps">
        {apps.map((a) => (
          <option key={a} value={a} />
        ))}
      </datalist>
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-xs text-muted">
          {L('Name')}
          <input className="input indic mt-1" maxLength={60} value={r.name} onChange={(e) => setR({ name: e.target.value })} placeholder={L('e.g. Gym Mode')} />
        </label>
        <label className="text-xs text-muted">
          {L('Phrases that start it (comma-separated)')}
          <input className="input indic mt-1" value={edit.triggers} onChange={(e) => setEdit({ ...edit, triggers: e.target.value })} placeholder="gym mode, జిమ్ మోడ్, जिम मोड" />
        </label>
      </div>

      <p className="label mb-2 mt-5">{L('Steps (run in order)')}</p>
      {r.steps.length === 0 && <Empty>{L('No steps yet. Add one below.')}</Empty>}
      <ol className="space-y-2">
        {r.steps.map((s, i) => (
          <li key={i} className="rounded-xl border border-line bg-contrast/[0.02] p-3">
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs tabular-nums text-subtle">{i + 1}.</span>
              <span className="flex-1 text-sm font-medium">{'say' in s ? L('Say something') : L(STEP_NAMES[s.tool] ?? s.tool)}</span>
              <button className="btn-ghost !px-2 !py-0.5 text-xs" disabled={i === 0} onClick={() => move(i, -1)} aria-label={L('Move up')}>
                ↑
              </button>
              <button className="btn-ghost !px-2 !py-0.5 text-xs" disabled={i === r.steps.length - 1} onClick={() => move(i, 1)} aria-label={L('Move down')}>
                ↓
              </button>
              <button className="btn-danger !px-2 !py-0.5 text-xs" onClick={() => setR({ steps: r.steps.filter((_, j) => j !== i) })}>
                {L('Remove')}
              </button>
            </div>
            {'say' in s ? (
              <div className="mt-2 grid gap-2 sm:grid-cols-3">
                {(['en', 'te', 'hi'] as const).map((lng) => (
                  <input
                    key={lng}
                    className="input indic !py-1.5 text-sm"
                    maxLength={300}
                    placeholder={{ en: 'English', te: 'తెలుగు', hi: 'हिन्दी' }[lng]}
                    value={s.say[lng] ?? ''}
                    onChange={(e) => setStep(i, { say: { ...s.say, [lng]: e.target.value } })}
                  />
                ))}
              </div>
            ) : (
              <div className="mt-2 grid gap-2 sm:grid-cols-3">
                {Object.entries(byName[s.tool]?.params ?? {}).map(([k, p]) => field(i, s, k, p))}
                <label className="flex items-center gap-2 text-xs text-muted">
                  <input type="checkbox" className="accent-teal" checked={!!s.optional} onChange={(e) => setStep(i, { ...s, optional: e.target.checked })} />
                  {L('Skip if it fails')}
                </label>
              </div>
            )}
          </li>
        ))}
      </ol>
      {r.steps.length < 12 && (
        <select className="input mt-3 !w-auto" value="" onChange={(e) => addStep(e.target.value)} aria-label={L('Add a step')}>
          <option value="">{L('+ Add a step…')}</option>
          <option value="say">{L('Say something')}</option>
          {choices.map((n) => (
            <option key={n} value={n}>
              {L(STEP_NAMES[n])}
            </option>
          ))}
        </select>
      )}

      <div className="mt-5 flex justify-end gap-2">
        <button className="btn-ghost" onClick={() => setEdit(null)}>
          {L('Cancel')}
        </button>
        <button className="btn-primary" disabled={!r.name.trim() || !edit.triggers.trim() || r.steps.length === 0} onClick={onSave}>
          {L('Save routine')}
        </button>
      </div>
    </Section>
  )
}

/** A stable id from the name ("Gym Mode" → gym_mode); Telugu/Hindi names get routine_N. */
function uniqueId(name: string, list: Routine[]) {
  const base = name.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_|_$/g, '').slice(0, 32) || 'routine'
  const ids = new Set(list.map((r) => r.id))
  if (!ids.has(base)) return base
  let n = 2
  while (ids.has(`${base}_${n}`)) n++
  return `${base}_${n}`
}
