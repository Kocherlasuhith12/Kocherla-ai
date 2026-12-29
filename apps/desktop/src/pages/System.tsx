import { useEffect, useState } from 'react'
import { api, type Status } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import { Empty, ErrorText, Section, Stat } from '../components/ui'

interface Snapshot {
  cpu_percent: number
  cpu_per_core: number[]
  ram_total_gb: number
  ram_used_percent: number
  ram_available_gb: number
  kocherla_rss_mb: number
  inference_engine_rss_mb: number | null
  battery_percent: number | null
  plugged_in: boolean | null
  gpu: { available: boolean; reason: string }
  inference: { available: boolean; loaded?: { model: string; size_bytes: number; context: number; expires_at: string }[] }
  stt_loaded: string[]
}
type StatBlock = { n: number; median: number; p90: number; min: number; max: number } | null
interface Summary {
  turns: number
  [k: string]: unknown
  errors: { ts: number; where: string; message: string }[]
}

export function SystemPage() {
  const L = useT()
  const f = useFmt()
  const [s, setS] = useState<Snapshot | null>(null)
  const [m, setM] = useState<Summary | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    const tick = () => {
      api.get<Snapshot>('/api/system').then(setS).catch((e) => setErr(e.message))
      api.get<Summary>('/api/metrics').then(setM).catch(() => {})
    }
    tick()
    const id = setInterval(tick, 2000)
    return () => clearInterval(id)
  }, [])
  const NA = <span className="text-sm font-normal text-subtle">{L('not measured')}</span>
  const block = (k: string) => m?.[k] as StatBlock
  const fmt = (b: StatBlock, unit = 's') => (b ? `${b.median}${unit}` : NA)
  return (
    <div className="space-y-6">
      <ErrorText error={err} />
      <Section title={L('This computer')} subtitle={L('Live values, refreshed every 2 seconds.')}>
        {!s ? (
          <Empty>{L('Measuring…')}</Empty>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat label="CPU" value={`${s.cpu_percent.toFixed(0)}%`} />
              <Stat label={L('RAM used')} value={`${s.ram_used_percent.toFixed(0)}%`} hint={L('{n} GB total', { n: s.ram_total_gb })} />
              <Stat label={L('RAM free')} value={`${s.ram_available_gb} GB`} />
              <Stat label={L('Battery')} value={s.battery_percent != null ? `${s.battery_percent}%${s.plugged_in ? ' ⚡' : ''}` : NA} />
              <Stat label={L('KOCHERLA process')} value={`${s.kocherla_rss_mb} MB`} hint={L('Includes loaded speech models')} />
              <Stat label={L('Inference engine')} value={s.inference_engine_rss_mb != null ? `${(s.inference_engine_rss_mb / 1024).toFixed(2)} GB` : NA} hint={L('Resident memory of Ollama / llama.cpp processes')} />
              <Stat label="iGPU" value={NA} hint={s.gpu.reason} />
              <Stat label={L('Speech models loaded')} value={s.stt_loaded.length ? s.stt_loaded.join(', ') : L('none')} />
            </div>
            <div className="mt-4 flex h-16 items-end gap-1" aria-label={L('Per-core CPU usage')}>
              {s.cpu_per_core.map((c, i) => (
                <div key={i} className="flex-1 rounded-t bg-gradient-to-t from-teal/40 to-saffron/80" style={{ height: `${Math.max(3, c)}%` }} title={`core ${i}: ${c}%`} />
              ))}
            </div>
            <p className="mt-3 text-xs text-subtle">
              {L('Loaded LLMs:')}{' '}
              {s.inference.loaded?.length
                ? s.inference.loaded.map((l) => `${l.model} (ctx ${l.context}, ${L('unloads {time}', { time: new Date(l.expires_at).toLocaleTimeString() })})`).join('; ')
                : L('none')}
            </p>
          </>
        )}
      </Section>
      <Section title={L('Voice pipeline latency')} subtitle={L('Medians over the last {n} measured turns. Nothing is shown until something has been measured.', { n: m?.turns ?? 0 })}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label={L('Speech → text')} value={fmt(block('stt_s'))} hint={L('Whisper processing time')} />
          <Stat label={L('STT real-time factor')} value={fmt(block('stt_rtf'), '×')} />
          <Stat label={L('LLM first token')} value={fmt(block('llm_ttft_s'))} />
          <Stat label={L('Tokens / second')} value={fmt(block('tokens_per_s'), '')} />
          <Stat label={L('End of speech → first audio')} value={fmt(block('first_audio_s'))} />
          <Stat label={L('TTS real-time factor')} value={fmt(block('tts_rtf'), '×')} />
          <Stat label={L('Whole turn')} value={fmt(block('turn_s'))} />
        </div>
      </Section>
      <Section title={L('Recent errors')}>
        {!m?.errors.length ? (
          <Empty>{L('No errors recorded.')}</Empty>
        ) : (
          <ul className="space-y-1 text-sm">
            {m.errors.map((e, i) => (
              <li key={i} className="text-kumkum">
                <span className="text-subtle">{f.dateTime(e.ts)} · {e.where}:</span> {e.message}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  )
}

interface ToolsInfo {
  tools: { name: string; description: string; requires_confirmation: boolean; risk: string }[]
  approved_folders: string[]
  enabled_apps: string[]
  available_apps: string[]
  weather_enabled: boolean
  web_search_enabled: boolean
  news_enabled: boolean
  youtube_api_key_set: boolean
  serpapi_api_key_set: boolean
  brave_api_key_set: boolean
  auto_web_search: boolean
  typing_enabled: boolean
  power_control_enabled: boolean
  background_wake: boolean
  search_usage: { month: string; serpapi: number; brave: number; limits: { serpapi: number; brave: number } }
}
type ToolsPatch = Partial<Omit<ToolsInfo, 'youtube_api_key_set' | 'serpapi_api_key_set' | 'brave_api_key_set' | 'search_usage'>> & {
  youtube_api_key?: string
  serpapi_api_key?: string
  brave_api_key?: string
}

/** A saved-locally API key field: the key is sent once and never shown again. */
function KeyField({ saved, label, placeholder, onSave }: { saved: boolean; label: string; placeholder: string; onSave: (key: string) => Promise<void> }) {
  const L = useT()
  const [value, setValue] = useState('')
  return (
    <form
      className="mt-2 flex gap-2"
      onSubmit={(e) => {
        e.preventDefault()
        if (value.trim()) void onSave(value.trim()).then(() => setValue(''))
      }}
    >
      <input
        className="input"
        type="password"
        autoComplete="off"
        placeholder={saved ? L('Replace the saved key') : placeholder}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        aria-label={label}
      />
      <button className="btn-ghost" disabled={!value.trim()}>
        {L('Save')}
      </button>
      {saved && (
        <button type="button" className="btn-ghost" onClick={() => void onSave('')}>
          {L('Remove')}
        </button>
      )}
    </form>
  )
}
interface Audit {
  id: number
  ts: number
  tool: string
  args: string
  status: string
  result: string
  confirmed: number
  origin: string
}

const STATUSES = ['ok', 'error', 'rejected', 'pending_confirmation', 'declined', 'expired', 'setting', 'unverified']

export function ToolsPage() {
  const L = useT()
  const f = useFmt()
  const [info, setInfo] = useState<ToolsInfo | null>(null)
  const [audit, setAudit] = useState<Audit[]>([])
  const [folder, setFolder] = useState('')
  const [ytKey, setYtKey] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const load = () => {
    api.get<ToolsInfo>('/api/tools').then(setInfo).catch((e) => setErr(e.message))
    api.get<Audit[]>('/api/tools/audit?limit=100').then(setAudit).catch(() => {})
  }
  useEffect(load, [])
  const save = async (patch: ToolsPatch) => {
    setErr(null)
    try {
      setInfo(await api.put<ToolsInfo>('/api/tools/settings', patch))
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }
  const online = <span className="chip border-saffron/40 text-saffron">{L('uses the internet')}</span>
  return (
    <div className="space-y-6">
      <ErrorText error={err} />
      <Section title={L('Permissions')} subtitle={L('KOCHERLA cannot run shell commands. It can only use the tools below, inside the limits you set here.')}>
        {info && (
          <div className="grid gap-6 md:grid-cols-2">
            <div>
              <p className="label mb-2">{L('Applications it may open')}</p>
              {info.available_apps.map((a) => (
                <label key={a} className="flex items-center gap-2 py-1 text-sm">
                  <input
                    type="checkbox"
                    className="accent-teal"
                    checked={info.enabled_apps.includes(a)}
                    onChange={(e) => save({ enabled_apps: e.target.checked ? [...info.enabled_apps, a] : info.enabled_apps.filter((x) => x !== a) })}
                  />
                  {a.replace('_', ' ')}
                </label>
              ))}
            </div>
            <div>
              <p className="label mb-2">{L('Folders it may search and organise')}</p>
              {info.approved_folders.length === 0 && <p className="text-sm text-subtle">{L('No folders approved.')}</p>}
              {info.approved_folders.map((fo) => (
                <div key={fo} className="flex items-center justify-between gap-2 py-1 text-sm">
                  <span className="truncate font-mono text-xs">{fo}</span>
                  <button className="btn-ghost !px-2 !py-0.5 text-xs" onClick={() => save({ approved_folders: info.approved_folders.filter((x) => x !== fo) })}>
                    {L('Remove')}
                  </button>
                </div>
              ))}
              <form
                className="mt-2 flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault()
                  if (folder.trim()) void save({ approved_folders: [...info.approved_folders, folder.trim()] }).then(() => setFolder(''))
                }}
              >
                <input className="input" placeholder="C:\Users\you\Documents\Notes" value={folder} onChange={(e) => setFolder(e.target.value)} aria-label={L('Folder path')} />
                <button className="btn-ghost">{L('Approve')}</button>
              </form>
            </div>
          </div>
        )}
        {info && (
          <div className="mt-5 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-teal" checked={info.weather_enabled} onChange={(e) => save({ weather_enabled: e.target.checked })} />
              {L('Live weather')} {online}
            </label>
            <p className="indic mt-1 text-xs text-muted">
              {L('Ask “weather in Hyderabad”, “హైదరాబాద్ వాతావరణం” or “दिल्ली का मौसम”. Only the city name is sent, to Open-Meteo (free, no account). Everything else in KOCHERLA stays offline.')}{' '}
              {L('Weather data by')}{' '}
              <a className="underline" href="https://open-meteo.com/" target="_blank" rel="noreferrer">
                Open-Meteo.com
              </a>{' '}
              (CC BY 4.0).
            </p>
          </div>
        )}
        {info && (
          <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-teal" checked={info.web_search_enabled} onChange={(e) => save({ web_search_enabled: e.target.checked })} />
              {L('Web search')} {online}
            </label>
            <p className="indic mt-1 text-xs text-muted">
              {L('Ask “search crime rate in India”, “చార్మినార్ గురించి వెతుకు”, “ताजमहल के बारे में खोजो”. Only the search words are sent: to Google through SerpApi with your key, then Brave Search with your key, and to Wikipedia and DuckDuckGo only when neither can answer. The local model then answers from the results and names the source.')}
            </p>
            <label className="mt-3 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="accent-teal"
                disabled={!info.web_search_enabled}
                checked={info.auto_web_search}
                onChange={(e) => save({ auto_web_search: e.target.checked })}
              />
              {L('Search automatically for current facts')}
            </label>
            <p className="indic mt-1 text-xs text-muted">
              {L('Questions about rates, prices, statistics, results, “latest” or “current”, like “what is the crime rate in India?”, are searched without saying “search”. Questions about you or your own things (my, నా, मेरा, notes, contacts) are never sent.')}
            </p>

            <div className="mt-4 grid gap-4 md:grid-cols-2">
              <div>
                <p className="flex flex-wrap items-center gap-2 text-sm">
                  {L('Google search (SerpApi)')} <span className="chip">{L('main')}</span>
                  {info.serpapi_api_key_set && <span className="chip border-teal/40 text-teal">{L('key saved')}</span>}
                </p>
                <p className="mt-1 text-xs text-muted">
                  {L('Google’s results through SerpApi, a third-party service. Free plan: 250 searches a month, no card. Sign up at serpapi.com and copy the key from “Api Key”.')}{' '}
                  {L('{used} of {limit} used this month', { used: info.search_usage.serpapi, limit: info.search_usage.limits.serpapi })}
                </p>
                <KeyField
                  saved={info.serpapi_api_key_set}
                  label={L('SerpApi key')}
                  placeholder={L('Paste your SerpApi key')}
                  onSave={(k) => save({ serpapi_api_key: k })}
                />
              </div>
              <div>
                <p className="flex flex-wrap items-center gap-2 text-sm">
                  {L('Brave Search')} <span className="chip">{L('backup')}</span>
                  {info.brave_api_key_set && <span className="chip border-teal/40 text-teal">{L('key saved')}</span>}
                </p>
                <p className="mt-1 text-xs text-muted">
                  {L('Used when SerpApi has no key, is used up or fails. Free $5 monthly credit (about 1,000 searches); sign-up asks for a card. KOCHERLA stops at its own limit so it stays inside the free credit. Results by Brave Search.')}{' '}
                  {L('{used} of {limit} used this month', { used: info.search_usage.brave, limit: info.search_usage.limits.brave })}
                </p>
                <KeyField
                  saved={info.brave_api_key_set}
                  label={L('Brave Search key')}
                  placeholder={L('Paste your Brave Search key')}
                  onSave={(k) => save({ brave_api_key: k })}
                />
              </div>
            </div>
            <p className="mt-3 text-xs text-subtle">{L('Keys stay on this computer and are never shown again.')}</p>
          </div>
        )}
        {info && (
          <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-teal" checked={info.news_enabled} onChange={(e) => save({ news_enabled: e.target.checked })} />
              {L('News headlines')} {online}
            </label>
            <p className="indic mt-1 text-xs text-muted">
              {L('Only when you ask: “what’s the news”, “cricket news”, “తాజా వార్తలు చెప్పు”, “आज की खबरें सुनाओ”. Reads the top headlines as published, from the public Google News feed (BBC News if it cannot be reached), with links in the chat. Only the topic words and the language are sent. Free, no account; for personal, non-commercial use.')}
            </p>
          </div>
        )}
        {info && (
          <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <p className="text-sm">{L('Desktop control')}</p>
            <p className="indic mt-1 text-xs text-muted">
              {L('Switching, minimising and snapping windows, locking the PC, screenshots (saved on this computer only), dark mode and Settings pages are always available. These two can be turned off:')}
            </p>
            <label className="mt-2 flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-teal" checked={info.typing_enabled} onChange={(e) => save({ typing_enabled: e.target.checked })} />
              {L('Type and press keys in other apps')}
            </label>
            <p className="indic mt-1 text-xs text-muted">
              {L('“Type hello in Notepad”, “press Ctrl S”, “copy that”. Never in terminals, the Run box or password boxes; typing never presses Enter.')}
            </p>
            <label className="mt-2 flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-teal" checked={info.power_control_enabled} onChange={(e) => save({ power_control_enabled: e.target.checked })} />
              {L('Shut down, restart and sleep')}
            </label>
            <p className="indic mt-1 text-xs text-muted">{L('Always asks first, and waits a minute; say “cancel shutdown” to stop it.')}</p>
            <label className="mt-2 flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-teal" checked={info.background_wake} onChange={(e) => save({ background_wake: e.target.checked })} />
              {L('Listen for “Hey Kocherla” in the background')}
            </label>
            <p className="indic mt-1 text-xs text-muted">
              {L('Desktop app only. While the KOCHERLA window is minimised or closed to the tray, the microphone stays on and only the wake phrase is checked, on this computer. Saying it opens KOCHERLA at the top of the screen.')}
            </p>
          </div>
        )}
        {info && (
          <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <p className="flex items-center gap-2 text-sm">
              {L('YouTube playback')} <span className="chip">{L('optional key')}</span>
              {info.youtube_api_key_set && <span className="chip border-teal/40 text-teal">{L('key saved')}</span>}
            </p>
            <p className="indic mt-1 text-xs text-muted">
              {L('“Play Shape of You on YouTube” opens the first video in your browser when you add your own free YouTube Data API key (Google Cloud console → enable “YouTube Data API v3” → Credentials → API key; about 100 plays a day for free). Without a key, KOCHERLA opens the search results instead. The key stays on this computer and is never shown again.')}
            </p>
            <form
              className="mt-2 flex gap-2"
              onSubmit={(e) => {
                e.preventDefault()
                if (ytKey.trim()) void save({ youtube_api_key: ytKey.trim() }).then(() => setYtKey(''))
              }}
            >
              <input
                className="input"
                type="password"
                autoComplete="off"
                placeholder={info.youtube_api_key_set ? L('Replace the saved key') : L('Paste your YouTube API key')}
                value={ytKey}
                onChange={(e) => setYtKey(e.target.value)}
                aria-label={L('YouTube API key')}
              />
              <button className="btn-ghost" disabled={!ytKey.trim()}>
                {L('Save')}
              </button>
              {info.youtube_api_key_set && (
                <button type="button" className="btn-ghost" onClick={() => save({ youtube_api_key: '' })}>
                  {L('Remove')}
                </button>
              )}
            </form>
          </div>
        )}
        {info && <SpotifyBox />}
        {info && (
          <div className="mt-5 flex flex-wrap gap-2">
            {info.tools.map((t) => (
              <span key={t.name} className={`chip ${t.requires_confirmation ? 'border-saffron/40 text-saffron' : ''}`} title={t.description}>
                {t.name}
                {t.requires_confirmation && ` · ${L('asks first')}`}
              </span>
            ))}
          </div>
        )}
      </Section>
      <Section
        title={L('Audit log')}
        subtitle={L('Every tool request, confirmation and result.')}
        action={
          <button className="btn-ghost text-xs" onClick={load}>
            {L('Refresh')}
          </button>
        }
      >
        {audit.length === 0 ? (
          <Empty>{L('No tool activity yet.')}</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-muted">
                <tr>
                  <th className="py-1.5 pr-3">{L('Time')}</th>
                  <th className="pr-3">{L('Tool')}</th>
                  <th className="pr-3">{L('From')}</th>
                  <th className="pr-3">{L('Status')}</th>
                  <th>{L('Details')}</th>
                </tr>
              </thead>
              <tbody>
                {audit.map((a) => (
                  <tr key={a.id} className="border-t border-line align-top">
                    <td className="whitespace-nowrap py-1.5 pr-3 text-subtle">{f.dateTime(a.ts)}</td>
                    <td className="pr-3 font-medium">{a.tool}</td>
                    <td className="pr-3">{a.origin === 'ui' ? L('this app') : a.origin === 'voice' ? L('voice') : a.origin}</td>
                    <td className={`pr-3 ${a.status === 'ok' ? 'text-teal' : a.status === 'error' ? 'text-kumkum' : 'text-saffron'}`}>
                      {STATUSES.includes(a.status) ? L(a.status) : a.status}
                    </td>
                    <td className="max-w-md truncate font-mono text-muted" title={`${a.args} → ${a.result}`}>
                      {a.args} → {a.result}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>
    </div>
  )
}

export function SettingsPage({ status, theme, setTheme }: { status: Status | null; theme: 'dark' | 'light'; setTheme: (t: 'dark' | 'light') => void }) {
  const L = useT()
  const [msg, setMsg] = useState<string | null>(null)
  return (
    <div className="space-y-6">
      <Section title={L('Appearance')}>
        <div className="flex gap-2">
          {(['dark', 'light'] as const).map((t) => (
            <button key={t} className={theme === t ? 'btn-primary' : 'btn-ghost'} onClick={() => setTheme(t)}>
              {t === 'dark' ? L('Dark') : L('Light')}
            </button>
          ))}
        </div>
      </Section>
      <Section title={L('Privacy & data')} subtitle={L('Everything below is stored only on this computer.')}>
        <p className="text-sm text-fg">
          {L('Data folder:')} <span className="font-mono text-xs">{status?.data_dir ?? '…'}</span>
        </p>
        <ul className="indic mt-3 list-inside list-disc space-y-1 text-sm text-muted">
          <li>{L('No account, no telemetry, no cloud inference.')}</li>
          <li>{L('Microphone audio is processed in memory and never saved.')}</li>
          <li>{L('The internet is used only for model downloads and for the online features you turn on in Tools & Permissions (weather, web search, news, YouTube). WhatsApp messages go through your own WhatsApp app.')}</li>
        </ul>
        <div className="mt-4 flex flex-wrap gap-2">
          <a className="btn-ghost" href="/api/privacy/export" download>
            {L('Export my data (JSON)')}
          </a>
          <button
            className="btn-danger"
            onClick={async () => {
              if (prompt(L('This deletes all conversations, memories, notes, reminders, tasks, contacts and the audit log. Type ERASE to confirm.')) !== 'ERASE') return
              await api.post('/api/privacy/erase?confirm=ERASE')
              setMsg(L('All local data was erased.'))
            }}
          >
            {L('Erase all my data')}
          </button>
        </div>
        {msg && <p className="mt-2 text-sm text-teal">{msg}</p>}
      </Section>
      <Section title={L('Open WebUI workbench')} subtitle={L('Optional prototyping workbench for text chat, documents (RAG) and model experiments. Runs separately; see integrations/openwebui/README.md.')}>
        <a className="btn-ghost" href="http://127.0.0.1:3000" target="_blank" rel="noreferrer">
          {L('Open workbench')} ↗
        </a>
      </Section>
    </div>
  )
}

interface SpotifyStatus {
  client_id_set: boolean
  connected: boolean
  premium: boolean | null
  redirect_uri: string
}

/** Connect the user's own Spotify account (backend/actions/spotify.py). */
function SpotifyBox() {
  const L = useT()
  const [st, setSt] = useState<SpotifyStatus | null>(null)
  const [cid, setCid] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [waiting, setWaiting] = useState(false)
  useEffect(() => {
    api.get<SpotifyStatus>('/api/spotify/status').then(setSt).catch((e) => setErr(e.message))
  }, [])
  useEffect(() => {
    if (!waiting) return
    const id = setInterval(() => {
      api
        .get<SpotifyStatus>('/api/spotify/status')
        .then((x) => {
          setSt(x)
          if (x.connected) setWaiting(false)
        })
        .catch(() => {})
    }, 2000)
    const stop = setTimeout(() => setWaiting(false), 600000)
    return () => {
      clearInterval(id)
      clearTimeout(stop)
    }
  }, [waiting])
  const run = async (f: () => Promise<unknown>) => {
    setErr(null)
    try {
      await f()
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  if (!st) return <ErrorText error={err} />
  return (
    <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
      <p className="flex items-center gap-2 text-sm">
        {L('Spotify')} <span className="chip">{L('your account')}</span>
        {st.connected && <span className="chip border-teal/40 text-teal">{L('connected')}</span>}
        {st.connected && st.premium === false && <span className="chip border-saffron/40 text-saffron">{L('not Premium')}</span>}
      </p>
      <p className="indic mt-1 text-xs text-muted">
        {L('“Play Believer on Spotify”, “play my liked songs on Spotify”, “what’s playing on Spotify”. KOCHERLA plays in your own Spotify app through Spotify’s official API; starting songs needs Premium (Spotify’s rule). Without connecting, it opens Spotify search instead.')}
      </p>
      {!st.connected && (
        <ol className="indic mt-2 list-decimal space-y-0.5 pl-5 text-xs text-muted">
          <li>{L('Go to developer.spotify.com/dashboard, log in, and press “Create app” (free).')}</li>
          <li>
            {L('Under “Redirect URIs” add exactly:')} <code className="select-all text-fg">{st.redirect_uri}</code>
          </li>
          <li>{L('Tick “Web API”, save, then copy the app’s Client ID here. No client secret is needed.')}</li>
          <li>{L('Press Connect and log in with Spotify in your browser.')}</li>
        </ol>
      )}
      <form
        className="mt-2 flex flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          if (cid.trim())
            void run(async () => {
              setSt(await api.put<SpotifyStatus>('/api/spotify/client_id', { client_id: cid.trim() }))
              setCid('')
            })
        }}
      >
        <input
          className="input"
          autoComplete="off"
          placeholder={st.client_id_set ? L('Replace the saved Client ID') : L('Paste your Spotify Client ID')}
          value={cid}
          onChange={(e) => setCid(e.target.value)}
          aria-label={L('Spotify Client ID')}
        />
        <button className="btn-ghost" disabled={!cid.trim()}>
          {L('Save')}
        </button>
        {st.client_id_set && (
          <button
            type="button"
            className="btn-ghost"
            onClick={() =>
              void run(async () => {
                await api.post('/api/spotify/connect')
                setWaiting(true)
              })
            }
          >
            {st.connected ? L('Reconnect') : L('Connect')}
          </button>
        )}
        {st.connected && (
          <button
            type="button"
            className="btn-ghost"
            onClick={() => void run(async () => setSt(await api.post<SpotifyStatus>('/api/spotify/disconnect')))}
          >
            {L('Disconnect')}
          </button>
        )}
      </form>
      {waiting && !st.connected && <p className="indic mt-1 text-xs text-muted">{L('Waiting for you to log in in the browser…')}</p>}
      <ErrorText error={err} />
    </div>
  )
}
