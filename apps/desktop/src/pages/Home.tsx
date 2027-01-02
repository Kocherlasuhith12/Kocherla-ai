import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Composer } from '../components/Composer'
import { api, ApiError, runTool, type Reminder, type Status, type Task, type ToolResult } from '../lib/api'
import type { Talk } from '../lib/assistant'
import { DayToggle } from '../components/DayToggle'
import { TaskMark } from '../components/TaskMark'
import { themeOf, type DayPart } from '../lib/daytime'
import { greetingFor, NEXT_STATE, nextUp, STATE_NAME, taskState, todayTasks, WEATHER_OLD_S, weatherDue, weatherWords } from '../lib/home'
import { LOCALE, useFmt, useLang, useT } from '../lib/i18n'
import { useLocal, type Local } from '../lib/local'
import { useMedia } from '../lib/media'
import { engineName, type Page } from '../lib/nav'
import type { SecurityStatus } from '../lib/security'

/** The day at a glance, and a place to ask. Everything comes from KOCHERLA's own data; nothing is filled in. */
export function HomePage({
  talk,
  status,
  offline,
  engineUp,
  engineStarting,
  security,
  tasks,
  reminders,
  go,
  part,
  setPart,
}: {
  talk: Talk
  status: Status | null
  offline: boolean
  engineUp: boolean
  engineStarting: boolean
  security: SecurityStatus | null
  tasks: Local<Task[]>
  reminders: Local<Reminder[]>
  go: (page: Page) => void
  part: DayPart
  setPart: (part: DayPart) => void
}) {
  const L = useT()
  const now = useMinute()
  const [text, setText] = useState('')
  const input = useRef<HTMLInputElement>(null)
  const phone = useLocal<PhoneStatus>('/api/phone/status', 10000)
  const weather = useWeather(now, talk.view === 'thinking' || talk.view === 'speaking')
  const fill = (s: string) => {
    setText(s)
    input.current?.focus()
  }
  return (
    <div className="fit flex flex-1 flex-col wide:min-h-0">
      <div className="page-scroll fade-scroll flex-1 px-4 pt-6 wide:min-h-0 wide:overflow-y-auto wide:px-11 wide:pt-9">
        <div className="flex flex-col gap-6 pb-2">
          <Header now={now} weather={weather} phone={phone.data} reminders={reminders.data} askWeather={() => fill(L('What’s the weather today?'))} toggle={<DayToggle part={part} onChange={setPart} />} />
          <div className="flex flex-wrap items-stretch gap-5">
            {!tasks.denied && <Today tasks={tasks} now={now} />}
            <div className="flex min-w-0 flex-[2_1_300px] flex-col gap-5">
              <Music />
              {!phone.denied && <Phone status={phone.data} err={phone.err} go={go} />}
              <dl className="flex flex-col gap-2 px-1 pt-1 text-[14px]">
                <Fact name={L('Model')} fix={!offline && status && !engineUp && !engineStarting ? () => go('engines') : undefined}>
                  {offline
                    ? L('Local service unreachable')
                    : !status
                      ? '…'
                      : engineUp
                        ? L('{model} on {engine}', { model: status.default_model, engine: engineName(status.default_provider) })
                        : engineStarting
                          ? L('{model} is loading…', { model: status.default_model })
                          : L('The AI model is not running')}
                </Fact>
                <Fact name={L('Speech')} fix={status && !status.speech.stt_installed ? () => go('models') : undefined}>
                  {!status ? '…' : status.speech.stt_installed ? L('Offline, ready') : L('Speech model missing')}
                </Fact>
                {security && (
                  <Fact name={L('Security')} fix={security.level !== 'ok' ? () => go('security') : undefined}>
                    {security.stopped ? L('Automation is stopped') : security.unseen.length ? L('New security alerts: {n}', { n: security.unseen.length }) : L('No alerts')}
                  </Fact>
                )}
              </dl>
            </div>
          </div>
        </div>
      </div>
      <div className="shrink-0 px-4 pb-6 pt-4 wide:px-11 wide:pb-7">
        <Composer talk={talk} theme={themeOf(part)} text={text} setText={setText} input={input} openTalk={() => go('conversations')} />
      </div>
    </div>
  )
}

/** One line of the quiet list. `fix`: something is wrong, and that page helps. */
function Fact({ name, fix, children }: { name: string; fix?: () => void; children: ReactNode }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <dt className="shrink-0 text-muted">{name}</dt>
      <dd className="min-w-0 text-right">
        {fix ? (
          <button className="ring-focus -my-3 rounded py-3 text-right font-medium underline underline-offset-2" onClick={fix}>
            {children}
          </button>
        ) : (
          children
        )}
      </dd>
    </div>
  )
}

// -- the greeting and the day in one line ---------------------------------------------------------------
function Header({ now, weather, phone, reminders, askWeather, toggle }: { now: Date; weather: Weather; phone: PhoneStatus | null; reminders: Reminder[] | null; askWeather: () => void; toggle: ReactNode }) {
  const L = useT()
  const f = useFmt()
  const lang = useLang()
  const connected = phone?.enabled ? phone.phones.find((p) => p.connected && p.info.battery != null) : undefined
  const link = 'ring-focus -my-2.5 rounded py-2.5 underline underline-offset-4 hover:text-fg'
  const parts: ReactNode[] = [
    (weather.now && (
      // the licence of the weather data asks for its source to be named, with a link
      <a className="ring-focus rounded hover:underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer noopener" title={L('Weather: {source}', { source: weather.source })}>
        {weather.now}
      </a>
    )) ||
      (weather.state === 'ask' && (
        <button className={link} disabled={weather.busy} onClick={weather.allow} title={L('You asked KOCHERLA to check with you before using the internet.')}>
          {L('Check the weather')}
        </button>
      )) ||
      (weather.state === 'city' && (
        <button className={link} onClick={askWeather}>
          {L('Choose a city for the weather')}
        </button>
      )),
    connected && L('phone at {n}%', { n: connected.info.battery! }),
    reminders && nextUp(reminders, now, L, f),
  ].filter(Boolean)
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="flex min-w-0 flex-col gap-2.5">
        <h1 className="greeting">{L(greetingFor(now.getHours()))}.</h1>
        <p className="min-h-[23px] text-[18px] text-muted">
          {parts.map((p, i) => (
            <span key={i}>
              {i > 0 && ' · '}
              {p}
            </span>
          ))}
        </p>
      </div>
      <div className="flex flex-col items-end gap-3 max-sm:w-full max-sm:flex-row-reverse max-sm:items-center max-sm:justify-between">
        {toggle}
        <p className="text-[15px] text-muted">
          <time dateTime={now.toISOString()}>
            {now.toLocaleDateString(LOCALE[lang], { weekday: 'long', day: 'numeric', month: 'long' })} · {f.time(now.getTime() / 1000)}
          </time>
        </p>
      </div>
    </header>
  )
}

/** The time, renewed at the start of every minute and when the window is looked at. */
function useMinute() {
  const [now, setNow] = useState(() => new Date())
  useEffect(() => {
    const tick = () => setNow(new Date())
    const timer = setTimeout(tick, 60000 - (Date.now() % 60000) + 50)
    window.addEventListener('focus', tick)
    return () => {
      clearTimeout(timer)
      window.removeEventListener('focus', tick)
    }
  }, [now])
  return now
}

interface WeatherNow {
  city: string
  temperature_c: number | null
  condition: string
  source: string
}
// Kept while the window is open, so going in and out of Home does not ask the weather service again.
let lastWeather: { at: number; w: WeatherNow } | null = null
let triedAt: number | null = null

/**
 * Live weather is off until the user turns it on (Tools & Permissions); only then is the city name sent,
 * at most every half hour. `answering`: KOCHERLA is busy with a question, perhaps the one that names the city.
 */
function useWeather(clock: Date, answering: boolean) {
  const L = useT()
  const f = useFmt()
  const [seen, setSeen] = useState(lastWeather)
  const [state, setState] = useState<'off' | 'city' | 'ask' | 'ready'>('off')
  const [busy, setBusy] = useState(false)
  const asked = useRef<string | null>(null) // waits for the user's yes
  const checking = useRef(false)

  const take = useCallback(async (request: () => Promise<ToolResult>) => {
    triedAt = Date.now() / 1000
    setBusy(true)
    try {
      const r = await request()
      if (r.status === 'needs_confirmation') {
        asked.current = r.action_id ?? null
        setState('ask')
      } else if (r.status === 'ok' && r.result && !('saved_at' in r.result)) { // not the saved forecast: this line is the weather now
        lastWeather = { at: Date.now() / 1000, w: r.result as unknown as WeatherNow }
        setSeen(lastWeather)
        setState('ready')
      } else setState(r.code === 'weather_no_city' ? 'city' : 'off') // off or out of reach: nothing is said about it
    } catch {
      setState('off')
    } finally {
      setBusy(false)
    }
  }, [])

  const check = useCallback(async (now: boolean) => {
    if (checking.current || document.hidden || asked.current) return
    checking.current = true
    try {
      const on = (await api.get<{ weather_enabled: boolean }>('/api/tools')).weather_enabled
      if (!on) {
        lastWeather = triedAt = null
        setSeen(null)
        setState('off')
      } else if (now || weatherDue(triedAt, Date.now() / 1000)) await take(() => runTool('get_weather', { city: '', day: 'today' }))
      else setState('ready')
    } catch (e) {
      if (e instanceof ApiError) setState('off') // otherwise the service is restarting: keep what is shown
    } finally {
      checking.current = false
    }
  }, [take])
  useEffect(() => {
    void check(false)
    const again = () => {
      if (triedAt && weatherDue(triedAt, Date.now() / 1000)) void check(false)
    }
    const timer = setInterval(again, 60000)
    window.addEventListener('focus', again)
    return () => {
      clearInterval(timer)
      window.removeEventListener('focus', again)
    }
  }, [check])
  useEffect(() => {
    if (!answering && state === 'city') void check(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when an answer ends
  }, [answering])

  const fresh = seen && clock.getTime() / 1000 - seen.at < WEATHER_OLD_S ? seen : null
  return {
    state,
    busy,
    now: fresh ? weatherWords(fresh.w, L) : '',
    source: fresh ? `${fresh.w.source}, ${f.time(fresh.at).replace(/\s/g, '\u00a0')}` : '', // the time stays on one line
    allow: () => {
      const id = asked.current
      asked.current = null
      void take(() => api.post<ToolResult>('/api/tools/confirm', { action_id: id, approve: true }))
    },
  }
}
type Weather = ReturnType<typeof useWeather>

// -- today's tasks -----------------------------------------------------------------------------------------
function Today({ tasks, now }: { tasks: Local<Task[]>; now: Date }) {
  const L = useT()
  const [text, setText] = useState('')
  const list = todayTasks(tasks.data ?? [], now)
  const done = list.filter((x) => x.done).length
  const run = async (fn: () => Promise<unknown>) => {
    try {
      await fn()
      await tasks.load()
    } catch (e) {
      tasks.setErr(e instanceof Error ? e.message : String(e))
    }
  }
  return (
    <section className="panel flex min-w-0 flex-[3_1_420px] flex-col px-5 py-5 wide:px-[26px] wide:py-6" aria-labelledby="today">
      <div className="flex items-center justify-between gap-3 pb-4">
        <h2 id="today" className="text-[20px] font-semibold tracking-[-0.02em]">
          {L('Today')}
        </h2>
        {list.length > 0 && <p className="text-[15px] text-muted">{L('{done} of {n} done', { done, n: list.length })}</p>}
      </div>
      {tasks.err && <p role="alert" className="pb-3 text-sm font-medium">{tasks.err}</p>}
      {list.length > 0 ? (
        <ul className="-mx-2.5 flex max-h-[max(236px,calc(100dvh/var(--fit)-546px))] flex-col gap-1.5 overflow-y-auto px-2.5">
          {list.map((x) => {
            const state = taskState(x)
            const next = NEXT_STATE[state]
            const label = L('{text}: {state}. Mark as {next}', { text: x.text, state: L(STATE_NAME[state]), next: L(STATE_NAME[next]) })
            return (
              <li key={x.id} className="flex min-h-[53px] shrink-0 items-center gap-3.5 border-t border-line">
                <button
                  className="ring-focus -ml-2.5 grid size-11 shrink-0 place-items-center rounded-full transition-colors hover:bg-hover"
                  onClick={() => void run(() => api.patch(`/api/tasks/${x.id}`, { status: next }))}
                  aria-label={label}
                  title={L('Mark as {next}', { next: L(STATE_NAME[next]) })}
                >
                  <TaskMark state={state} />
                </button>
                <span className={`min-w-0 flex-1 break-words py-1.5 ${x.done ? 'text-muted line-through' : ''}`}>{x.text}</span>
                <span className="shrink-0 text-[14px] text-muted">{L(STATE_NAME[state])}</span>
              </li>
            )
          })}
        </ul>
      ) : (
        <p className="border-t border-line py-6 leading-snug text-muted">{tasks.data ? L('Nothing to do. Add a task here, or say “add buy milk to my tasks”.') : L('Loading…')}</p>
      )}
      <form
        className="mt-1.5 flex gap-2.5 border-t border-line pt-3"
        onSubmit={(e) => {
          e.preventDefault()
          if (text.trim())
            void run(async () => {
              await api.post('/api/tasks', { text: text.trim() })
              setText('')
            })
        }}
      >
        <input
          className="ring-focus h-[46px] min-w-0 flex-1 rounded-xl border border-line bg-side px-4 text-[15px] normal-nums text-fg placeholder:text-hint"
          maxLength={300}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={L('Add a task')}
          aria-label={L('Add a task')}
        />
        <button className="ring-focus min-h-11 shrink-0 rounded-xl bg-fg px-5 text-[15px] font-medium text-canvas transition-opacity hover:opacity-85">{L('Add')}</button>
      </form>
    </section>
  )
}

// -- music -------------------------------------------------------------------------------------------------
/** Plays and pauses KOCHERLA's own player. With nothing on, the button does what "play Telugu songs" does. */
function Music() {
  const L = useT()
  const { s, active, busy, err, control, run } = useMedia()
  const [offer, setOffer] = useState<{ id: string; text: string } | null>(null) // it asks before going online
  const [starting, setStarting] = useState(false)
  const [none, setNone] = useState(false)
  const track = active ? s?.track : null
  const playing = s?.state === 'playing'
  const label = playing ? L('Pause music') : track ? L('Resume music') : L('Play Telugu songs')

  const start = async (request: () => Promise<ToolResult>) => {
    setStarting(true)
    setOffer(null)
    const r = await run(request)
    setStarting(false)
    setNone(r?.code === 'music_no_match' || r?.code === 'music_empty')
    if (r?.status === 'needs_confirmation' && r.action_id) setOffer({ id: r.action_id, text: r.summary ?? '' })
  }
  const line = track
    ? [!playing && L('Paused'), track.title, track.artist].filter(Boolean).join(' · ')
    : starting
      ? L('Looking for Telugu songs…')
      : L('Nothing playing. Try “play Telugu songs”.')
  return (
    <section className="panel flex flex-col gap-3 px-6 py-[22px]" aria-labelledby="music">
      <div className="flex items-center gap-4">
        <span className="grid size-[52px] shrink-0 place-items-center rounded-[14px] bg-side" aria-hidden>
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M9 18V5l12-2v13M3 18a3 3 0 1 0 6 0a3 3 0 1 0-6 0M15 16a3 3 0 1 0 6 0a3 3 0 1 0-6 0" />
          </svg>
        </span>
        <div className="min-w-0 flex-1">
          <h2 id="music" className="text-[17px] font-semibold">
            {L('Music')}
          </h2>
          <p className={`mt-1 text-[14px] text-muted ${track ? 'truncate' : ''}`} title={track ? line : undefined}>
            {line}
          </p>
        </div>
        <button
          className="ring-focus grid size-11 shrink-0 place-items-center rounded-full bg-fg text-canvas transition-opacity hover:opacity-85 disabled:opacity-50"
          disabled={busy || starting || !s}
          onClick={() => void (track ? control(playing ? 'pause' : 'resume') : start(() => runTool('media_play', { query: '', language: 'te', shuffle: true })))}
          aria-label={label}
          title={label}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
            {playing ? (
              <>
                <rect x="6" y="5" width="4" height="14" rx="1" />
                <rect x="14" y="5" width="4" height="14" rx="1" />
              </>
            ) : (
              <path d="M8 5l11 7-11 7z" />
            )}
          </svg>
        </button>
      </div>
      {err && !track && <p role="alert" className="indic break-words text-sm font-medium">{none ? L('There are no Telugu songs in your music folders.') : err}</p>}
      {offer && (
        <div className="text-sm" role="alertdialog" aria-label={L('Confirm action')}>
          <p className="break-words">{offer.text}</p>
          <div className="mt-2.5 flex gap-2">
            <button className="btn-primary min-h-11" onClick={() => void start(() => api.post<ToolResult>('/api/tools/confirm', { action_id: offer.id, approve: true }))}>
              {L('Allow')}
            </button>
            <button
              className="btn-ghost min-h-11"
              onClick={() => {
                void api.post('/api/tools/confirm', { action_id: offer.id, approve: false }).catch(() => {})
                setOffer(null)
              }}
            >
              {L('Deny')}
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

// -- the phone ---------------------------------------------------------------------------------------------
interface PhoneStatus {
  enabled: boolean
  phones: { id: string; name: string; connected: boolean; info: { battery?: number; charging?: boolean } }[]
}
function Phone({ status, err, go }: { status: PhoneStatus | null; err: string | null; go: (page: Page) => void }) {
  const L = useT()
  const phones = status?.enabled ? status.phones.slice(0, 3) : []
  if (!phones.length)
    return (
      <section className="panel px-6 py-[22px]" aria-labelledby="phone">
        <div className="flex items-center justify-between gap-4">
          <div className="min-w-0">
            <h2 id="phone" className="text-[17px] font-semibold">
              {L('Phone')}
            </h2>
            <p className="mt-1 text-[14px] text-muted">
              {!status ? (err ?? L('Loading…')) : status.enabled ? L('No phone is paired yet.') : L('Phone control is turned off.')}
            </p>
          </div>
          {status && (
            <button className="btn-ghost indic min-h-11 shrink-0" onClick={() => go('mobile')} aria-label={L('Mobile Companion')}>
              {L('Open')}
            </button>
          )}
        </div>
      </section>
    )
  return phones.map((p) => {
    const battery = p.connected ? p.info.battery : undefined
    return (
      <section key={p.id} className="panel flex flex-col gap-3.5 px-6 py-[22px]" aria-label={L('Phone')}>
        <div className="flex items-baseline justify-between gap-3">
          <div className="min-w-0">
            <h2 className="truncate text-[17px] font-semibold" title={p.name}>
              {p.name}
            </h2>
            <p className="mt-1 text-[14px] text-muted">
              {[p.connected ? L('Connected now') : L('Not connected'), p.connected && p.info.charging && L('charging')].filter(Boolean).join(' · ')}
            </p>
          </div>
          {battery != null && <p className="shrink-0 text-[30px] font-medium tracking-[-0.03em]">{battery}%</p>}
        </div>
        {battery != null && (
          <div className="h-2 overflow-hidden rounded-full bg-line" role="img" aria-label={L('Battery {n} percent', { n: battery })}>
            <div className="h-full rounded-full bg-fg" style={{ width: `${battery}%` }} />
          </div>
        )}
      </section>
    )
  })
}
