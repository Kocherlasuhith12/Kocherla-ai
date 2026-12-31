import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { api, ApiError, kindName, runTool, type Reminder, type Status, type Task, type ToolResult } from '../lib/api'
import { greetingFor, upcoming, weatherDue } from '../lib/home'
import { LOCALE, useFmt, useLang, useT } from '../lib/i18n'
import { useMedia } from '../lib/media'
import { clock } from '../lib/music'
import type { SecurityStatus } from '../lib/security'
import { KindIcon } from '../components/KindIcon'
import { Transport } from '../components/Transport'
import { ErrorText, Section } from '../components/ui'

type Go = (page: 'assistant' | 'reminders' | 'tasks' | 'music' | 'mobile' | 'tools' | 'security' | 'models' | 'engines') => void

/** The day at a glance. Everything here comes from KOCHERLA's own data; nothing is filled in. */
export function HomePage({ status, offline, engineUp, security, go }: { status: Status | null; offline: boolean; engineUp: boolean; security: SecurityStatus | null; go: Go }) {
  const L = useT()
  const lang = useLang()
  const now = new Date()
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-4 px-2 pb-3 pt-2">
        <div>
          <p className="indic font-display text-[32px] font-light leading-tight tracking-tight">{L(greetingFor(now.getHours()))}</p>
          <p className="indic mt-1 text-muted">{now.toLocaleDateString(LOCALE[lang], { weekday: 'long', day: 'numeric', month: 'long' })}</p>
        </div>
        <button className="btn-primary !px-5 !py-2.5" onClick={() => go('assistant')}>
          {L('Talk to KOCHERLA')}
        </button>
      </div>
      <div className="grid gap-3 lg:grid-cols-3">
        <NextUp go={go} />
        <ToDo go={go} />
        <Weather go={go} />
        <NowPlaying go={go} />
        <PhoneTile go={go} />
      </div>
      <Section title="KOCHERLA">
        {!status && !offline && <Quiet>{L('Loading…')}</Quiet>}
        <ul className="grid gap-x-6 gap-y-2.5 text-sm sm:grid-cols-2 xl:grid-cols-4" hidden={!status && !offline}>
          <Health ok={!offline} text={offline ? L('Local service unreachable') : L('Local service running')} />
          <Health ok={engineUp} text={engineUp ? `${status?.default_provider} · ${status?.default_model}` : L('Inference engine offline')} onClick={() => go('engines')} />
          <Health ok={!!status?.speech.stt_installed} text={status?.speech.stt_installed ? L('Offline speech ready') : L('Speech model missing')} onClick={() => go('models')} />
          {security && (
            <Health
              ok={security.level === 'ok'}
              text={security.stopped ? L('Automation is stopped') : security.unseen.length ? L('New security alerts: {n}', { n: security.unseen.length }) : L('No security alerts')}
              onClick={() => go('security')}
            />
          )}
        </ul>
      </Section>
    </div>
  )
}

function Health({ ok, text, onClick }: { ok: boolean; text: string; onClick?: () => void }) {
  const inner = (
    <>
      <span className={`size-2 shrink-0 rounded-full ${ok ? 'bg-teal' : 'bg-kumkum'}`} />
      <span className="indic truncate">{text}</span>
    </>
  )
  return (
    <li className={ok ? 'text-muted' : 'text-fg'}>
      {onClick ? (
        <button className="flex max-w-full items-center gap-2.5 text-left hover:text-fg hover:underline" onClick={onClick} title={text}>
          {inner}
        </button>
      ) : (
        <span className="flex items-center gap-2.5" title={text}>{inner}</span>
      )}
    </li>
  )
}

/** Local data, read again every `ms` and when the window is looked at. `denied`: a paired device without permission. */
function useLocal<T>(path: string, ms: number) {
  const [data, setData] = useState<T | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [denied, setDenied] = useState(false)
  const load = useCallback(async () => {
    try {
      setData(await api.get<T>(path))
      setErr(null)
    } catch (e) {
      if (e instanceof ApiError && e.status === 403) setDenied(true)
      else setErr(e instanceof Error ? e.message : String(e))
    }
  }, [path])
  useEffect(() => {
    if (denied) return
    void load()
    const id = setInterval(() => void load(), ms)
    const onFocus = () => void load()
    window.addEventListener('focus', onFocus)
    return () => {
      clearInterval(id)
      window.removeEventListener('focus', onFocus)
    }
  }, [load, ms, denied])
  return { data, err, denied, load, setErr }
}

const Open = ({ onClick, label }: { onClick: () => void; label: string }) => (
  <button className="btn-ghost shrink-0 !px-3 !py-1 text-xs" onClick={onClick} aria-label={label}>
    {useT()('Open')}
  </button>
)
const Quiet = ({ children }: { children: ReactNode }) => <p className="indic text-sm text-muted">{children}</p>

function NextUp({ go }: { go: Go }) {
  const L = useT()
  const f = useFmt()
  const { data, err, denied } = useLocal<Reminder[]>('/api/reminders', 10000)
  if (denied) return null
  const [first, ...rest] = upcoming(data ?? [], Date.now() / 1000)
  const name = (r: Reminder) => (r.text && r.text !== 'Alarm' && r.text !== 'Timer' ? r.text : kindName(r.kind ?? 'reminder', L))
  return (
    <Section title={L('Next up')} action={<Open onClick={() => go('reminders')} label={L('Reminders & Alarms')} />}>
      <ErrorText error={err} />
      {data && !first && <Quiet>{L('Nothing set. Say “set an alarm for 6:30 am”.')}</Quiet>}
      {first && (
        <>
          <div className="flex items-start gap-3">
            <span className="mt-1 grid size-9 shrink-0 place-items-center rounded-full bg-teal/15 text-teal" aria-hidden>
              <KindIcon kind={first.kind ?? 'reminder'} />
            </span>
            <div className="min-w-0">
              <p className="font-display text-2xl font-light tabular-nums">{f.time(first.due_at)}</p>
              <p className="indic break-words text-sm">{name(first)}</p>
              <p className="indic text-xs text-muted">{f.date(first.due_at)} · {f.until(first.due_at)}</p>
            </div>
          </div>
          {rest.length > 0 && (
            <ul className="mt-3 space-y-1.5 border-t border-line pt-3 text-sm">
              {rest.slice(0, 3).map((r) => (
                <li key={r.id} className="flex justify-between gap-3">
                  <span className="indic truncate text-muted">{name(r)}</span>
                  <span className="shrink-0 tabular-nums">{f.time(r.due_at)}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </Section>
  )
}

function ToDo({ go }: { go: Go }) {
  const L = useT()
  const { data, err, denied, load, setErr } = useLocal<Task[]>('/api/tasks?include_done=true', 10000)
  const [text, setText] = useState('')
  if (denied) return null
  const open = data?.filter((x) => !x.done) ?? []
  const run = async (fn: () => Promise<unknown>) => {
    try {
      await fn()
      await load()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }
  return (
    <div className="grid lg:col-span-2">
      <Section title={L('To-do')} subtitle={data ? L('{n} open', { n: open.length }) : undefined} action={<Open onClick={() => go('tasks')} label={L('Tasks')} />}>
        <ErrorText error={err} />
        <ul className="grid gap-x-6 sm:grid-cols-2">
          {open.slice(0, 6).map((x) => (
            <li key={x.id} className="flex items-center gap-3 py-1.5">
              <button
                className="grid size-6 shrink-0 place-items-center rounded-full border border-subtle transition hover:border-teal hover:bg-teal/20 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal"
                onClick={() => void run(() => api.patch(`/api/tasks/${x.id}`, { done: true }))}
                aria-label={L('Mark “{text}” as done', { text: x.text })}
                title={L('Mark as done')}
              />
              <span className="indic min-w-0 truncate text-sm" title={x.text}>{x.text}</span>
            </li>
          ))}
        </ul>
        {open.length > 6 && <p className="indic mt-1 text-xs text-muted">{L('and {n} more', { n: open.length - 6 })}</p>}
        <form
          className="mt-3 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            if (text.trim()) void run(async () => { await api.post('/api/tasks', { text: text.trim() }); setText('') })
          }}
        >
          <input className="input indic !rounded-full" maxLength={300} value={text} onChange={(e) => setText(e.target.value)} placeholder={L('Add a task')} aria-label={L('Add a task')} />
          <button className="btn-ghost shrink-0" disabled={!text.trim()}>{L('Add')}</button>
        </form>
      </Section>
    </div>
  )
}

interface WeatherNow {
  city: string
  temperature_c: number | null
  feels_like_c: number | null
  condition: string
  max_c: number | null
  min_c: number | null
  rain_chance_pct: number | null
  source: string
}
// Kept while the window is open, so going in and out of Home does not ask the weather service again.
let lastWeather: { at: number; w: WeatherNow } | null = null

/** Live weather is off until the user turns it on (Tools & Permissions); only then is the city name sent. */
function Weather({ go }: { go: Go }) {
  const L = useT()
  const f = useFmt()
  const [seen, setSeen] = useState(lastWeather)
  const [state, setState] = useState<'loading' | 'off' | 'city' | 'ask' | 'ready' | 'denied'>(lastWeather ? 'ready' : 'loading')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [city, setCity] = useState('')
  const asked = useRef<string | null>(null)

  const take = useCallback((r: ToolResult) => {
    if (r.status === 'needs_confirmation') {
      asked.current = r.action_id ?? null
      setState('ask')
    } else if (r.status === 'ok' && r.result) {
      lastWeather = { at: Date.now() / 1000, w: r.result as unknown as WeatherNow }
      setSeen(lastWeather)
      setState('ready')
    } else if (r.code === 'weather_off') setState('off')
    else if (r.code === 'weather_no_city') setState('city')
    else {
      setErr(r.error ?? L('That did not work.'))
      setState((s) => (s === 'loading' ? 'city' : s))
    }
  }, [L])
  const attempt = useCallback(async (fn: () => Promise<ToolResult>) => {
    setBusy(true)
    setErr(null)
    try {
      take(await fn())
    } catch (e) {
      if (e instanceof ApiError && e.status === 403) setState('denied')
      else setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }, [take])

  useEffect(() => {
    const check = async () => {
      try {
        const on = (await api.get<{ weather_enabled: boolean }>('/api/tools')).weather_enabled
        if (!on) return setState('off')
      } catch (e) {
        return setState(e instanceof ApiError && e.status === 403 ? 'denied' : 'off')
      }
      if (weatherDue(lastWeather?.at ?? null, Date.now() / 1000)) await attempt(() => runTool('get_weather', { city: '', day: 'today' }))
      else setState('ready')
    }
    void check()
  }, [attempt])

  if (state === 'denied') return null
  const deg = (v: number | null) => (v == null ? '–' : `${Math.round(v)}°`)
  const w = seen?.w
  return (
    <Section
      title={L('Weather')}
      action={
        state === 'ready' && (
          <button className="btn-ghost shrink-0 !px-3 !py-1 text-xs" disabled={busy} onClick={() => void attempt(() => runTool('get_weather', { city: w?.city ?? '', day: 'today' }))}>
            {L('Refresh')}
          </button>
        )
      }
    >
      <ErrorText error={err} />
      {state === 'off' && (
        <>
          <Quiet>{L('Live weather is off. It needs the internet, and sends only the name of your city.')}</Quiet>
          <button className="btn-ghost mt-3 !px-3 !py-1.5 text-xs" onClick={() => go('tools')}>{L('Open Tools & Permissions')}</button>
        </>
      )}
      {state === 'city' && (
        <form className="mt-1 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (city.trim()) void attempt(() => runTool('get_weather', { city: city.trim(), day: 'today' })) }}>
          <input className="input !rounded-full" maxLength={80} value={city} onChange={(e) => setCity(e.target.value)} placeholder={L('Your city')} aria-label={L('Your city')} />
          <button className="btn-ghost shrink-0" disabled={busy || !city.trim()}>{L('Show')}</button>
        </form>
      )}
      {state === 'ask' && (
        <>
          <Quiet>{L('You asked KOCHERLA to check with you before using the internet.')}</Quiet>
          <button className="btn-ghost mt-3 !px-3 !py-1.5 text-xs" disabled={busy} onClick={() => void attempt(() => api.post<ToolResult>('/api/tools/confirm', { action_id: asked.current, approve: true }))}>
            {L('Check the weather')}
          </button>
        </>
      )}
      {state === 'ready' && w && seen && (
        <>
          <div className="flex items-baseline gap-3">
            <p className="font-display text-[40px] font-light leading-none tabular-nums">{deg(w.temperature_c)}</p>
            <p className="min-w-0 text-sm">
              <span className="block truncate">{w.city}</span>
              <span className="block truncate text-muted">{w.condition}</span>
            </p>
          </div>
          <p className="indic mt-3 text-sm tabular-nums text-muted">
            {L('High {max}, low {min}', { max: deg(w.max_c), min: deg(w.min_c) })}
            {w.rain_chance_pct != null && ` · ${L('rain {n}%', { n: Math.round(w.rain_chance_pct) })}`}
          </p>
          <p className="mt-1 text-[11px] text-subtle">{w.source} · {f.time(seen.at)}</p>
        </>
      )}
    </Section>
  )
}

function NowPlaying({ go }: { go: Go }) {
  const L = useT()
  const { s, active, busy, err, control } = useMedia()
  const track = active ? s?.track : null
  const dur = track?.duration_s ?? 0
  return (
    <Section title={L('Music')} action={<Open onClick={() => go('music')} label={L('Music')} />}>
      <ErrorText error={err} />
      {track && s ? (
        <>
          <p className="indic truncate text-sm font-medium" title={track.title}>{track.title}</p>
          <p className="indic truncate text-xs tabular-nums text-muted">
            {[track.artist, track.album].filter(Boolean).join(' · ') || L('Local music')} · {clock(s.position_s)}{dur > 0 && ` / ${clock(dur)}`}
          </p>
          {dur > 0 && (
            <div className="my-2.5 h-1 overflow-hidden rounded-full bg-contrast/15" aria-hidden>
              <div className="h-full rounded-full bg-fg transition-[width] duration-1000 ease-linear" style={{ width: `${Math.min(100, (s.position_s / dur) * 100)}%` }} />
            </div>
          )}
          <Transport playing={s.state === 'playing'} busy={busy} control={(a) => void control(a)} />
        </>
      ) : (
        s && <Quiet>{L('Nothing is playing. Say “play Telugu songs”.')}</Quiet>
      )}
    </Section>
  )
}

interface PhoneStatus {
  enabled: boolean
  phones: { id: string; name: string; connected: boolean; info: { battery?: number; charging?: boolean } }[]
}
function PhoneTile({ go }: { go: Go }) {
  const L = useT()
  const { data, err, denied } = useLocal<PhoneStatus>('/api/phone/status', 10000)
  if (denied) return null
  return (
    <Section title={L('Phone')} action={<Open onClick={() => go('mobile')} label={L('Mobile Companion')} />}>
      <ErrorText error={err} />
      {data && !data.enabled && <Quiet>{L('Phone control is turned off.')}</Quiet>}
      {data?.enabled && !data.phones.length && <Quiet>{L('No phone is paired yet.')}</Quiet>}
      {data?.enabled && (
        <ul className="space-y-3">
          {data.phones.slice(0, 3).map((p) => (
            <li key={p.id} className="flex items-center gap-3">
              <span className={`size-2 shrink-0 rounded-full ${p.connected ? 'bg-teal' : 'bg-subtle'}`} />
              <span className="min-w-0 text-sm">
                <span className="block truncate font-medium">{p.name}</span>
                <span className="indic block text-xs text-muted">
                  {p.connected ? L('Connected now') : L('Not connected')}
                  {p.connected && p.info.battery != null && ` · ${L('Battery')} ${p.info.battery}%`}
                  {p.connected && p.info.charging && ` · ${L('charging')}`}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </Section>
  )
}
