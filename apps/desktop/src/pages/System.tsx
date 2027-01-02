import { useEffect, useState } from 'react'
import { api, onThisPc, runTool, type Status, type ToolResult } from '../lib/api'
import { after, finished, ORDER, started, verdict, type CheckResult, type CloseResult, type Report } from '../lib/checkup'
import { useFmt, useT } from '../lib/i18n'
import { soundsSwitched, type Sounds } from '../lib/sfx'
import type { ThemeSetting } from '../lib/daytime'
import { GLASS_LEVELS, type GlassLevel } from '../lib/glass'
import { Segmented } from '../components/Segmented'
import { Checks, UnusedApps } from '../components/SystemCheck'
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

/** "Check the system": the last check, a button for a new one, and the apps that can be closed. */
function SystemCheckSection() {
  const L = useT()
  const f = useFmt()
  const [report, setReport] = useState<Report | null>(null)
  const [busy, setBusy] = useState<'check' | 'apps' | null>(null)
  const [ending, setEnding] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    api.get<Partial<CheckResult>>('/api/system-check').then((r) => r.checks && setReport(finished(r as CheckResult))).catch(() => {})
  }, [])
  const failed = (r: ToolResult) => setErr(r.code === 'check_not_listed' ? L('This list is too old. Check again.') : (r.error ?? L('That did not work.')))
  const run = async (what: 'check' | 'apps', work: () => Promise<void>) => {
    setBusy(what)
    setErr(null)
    setEnding(null)
    try {
      await work()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
    setBusy(null)
  }
  const check = () =>
    run('check', async () => {
      const r = await runTool('system_check')
      if (r.status === 'ok') setReport(finished(r.result as unknown as CheckResult))
      else failed(r)
    })
  // The button names the app, and before ending one the page asks: that is the yes which the action waits for
  const finish = (tool: 'apps_close' | 'apps_end', apps: string[]) =>
    run('apps', async () => {
      const asked = await runTool(tool, { apps })
      const r = asked.status === 'needs_confirmation' ? await api.post<ToolResult>('/api/tools/confirm', { action_id: asked.action_id, approve: true }) : asked
      if (r.status === 'ok' || r.status === 'unverified') setReport((old) => old && after(old, r.result as unknown as CloseResult))
      else failed(r)
    })
  const shown = busy === 'check' ? started(ORDER) : report
  return (
    <Section
      title={L('System check')}
      subtitle={
        busy === 'check'
          ? L('Checking everything…')
          : report?.at
            ? `${verdict(report, L)} ${L('Checked at {time}.', { time: f.time(report.at) })}`
            : L('Looks at this computer and at what KOCHERLA needs, and finds open apps that you aren’t using. You can also say “check the system”.')
      }
      action={
        <button className="btn-primary h-10 shrink-0" onClick={check} disabled={busy !== null}>
          {report ? L('Check again') : L('Check now')}
        </button>
      }
    >
      <ErrorText error={err} />
      {shown && (
        <div className="grid gap-x-11 gap-y-5 md:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]" aria-busy={busy !== null}>
          <Checks report={shown} />
          {shown.done &&
            (shown.apps.length ? (
              <UnusedApps
                report={shown}
                acts={{ close: (n) => void finish('apps_close', n), end: (n) => void finish('apps_end', [n]), busy: busy !== null, ending, ask: setEnding }}
              />
            ) : (
              <p className="min-h-[34px] text-sm leading-[34px] text-muted">{L('No unused apps are open.')}</p>
            ))}
        </div>
      )}
    </Section>
  )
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
      {onThisPc && <SystemCheckSection />}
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
                <div key={i} className="flex-1 rounded-t bg-contrast/55" style={{ height: `${Math.max(3, c)}%` }} title={`core ${i}: ${c}%`} />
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
  device: string // the paired device that asked; '' = this computer
}

const STATUSES = ['ok', 'error', 'rejected', 'pending_confirmation', 'declined', 'expired', 'setting', 'unverified', 'blocked', 'cancelled']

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
              {L('Ask “search crime rate in India”, “చార్మినార్ గురించి వెతుకు”, “ताजमहल के बारे में खोजो”. Only the search words are sent: to Google through SerpApi with your key, then Brave Search with your key, and to Wikipedia and DuckDuckGo only when neither can answer. The local model then answers from the results and names the source. “Tell me more” reads the page behind a result, and “summarise https://…” or “read the link I copied” any public page: only that site is asked, without your sign-ins.')}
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
              {L('In Chrome, Edge, Brave, Opera and Vivaldi, KOCHERLA searches and plays on the YouTube page itself and needs no key. In other browsers, such as Firefox, “Play Shape of You on YouTube” opens the first video when you add your own free YouTube Data API key (Google Cloud console → enable “YouTube Data API v3” → Credentials → API key; about 100 plays a day for free), and the search results without one. The key stays on this computer and is never shown again.')}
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
          <details className="mt-5">
            <summary className="btn-ghost w-fit cursor-pointer list-none">{L('Show all {n} actions', { n: info.tools.length })}</summary>
            <div className="mt-3 flex flex-wrap gap-2">
            {info.tools.map((t) => (
              <span key={t.name} className={`chip ${t.requires_confirmation ? 'border-saffron/40 text-saffron' : ''}`} title={t.description}>
                {t.name}
                {t.requires_confirmation && ` · ${L('asks first')}`}
              </span>
            ))}
            </div>
          </details>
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
                    <td className="pr-3">{a.origin === 'ui' ? L('this app') : a.origin === 'voice' ? L('voice') : a.origin}{a.device && ` · ${a.device}`}</td>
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

const LOOKS: Record<GlassLevel, { label: string; about: string }> = {
  solid: { label: 'Plain', about: 'Black and white, with no picture behind the page. The least work for your graphics chip.' },
  frosted: { label: 'Frosted glass', about: 'Glass surfaces over a coloured picture. Softer and easier to read than clear glass.' },
  clear: { label: 'Clear glass', about: 'Shows more of what is behind the glass.' },
}

export function SettingsPage({
  status,
  theme,
  setTheme,
  look,
  setLook,
}: {
  status: Status | null
  theme: ThemeSetting
  setTheme: (t: ThemeSetting) => void
  look: GlassLevel
  setLook: (g: GlassLevel) => void
}) {
  const L = useT()
  const [msg, setMsg] = useState<string | null>(null)
  return (
    <div className="space-y-6">
      <Section title={L('Appearance')}>
        <div className="space-y-4">
          <div>
            <p className="mb-1.5 text-sm text-muted">{L('Theme')}</p>
            <Segmented label={L('Theme')} value={theme} options={[{ id: 'auto', label: L('By the clock') }, { id: 'light', label: L('Light') }, { id: 'dark', label: L('Dark') }]} onChange={setTheme} />
            <p className="indic mt-2 text-sm text-muted">
              {theme === 'auto'
                ? L('Light from 6 am, dark from 5 pm. The toggle on Home changes it for now; at the next morning, evening or night the clock decides again.')
                : L('It stays like this until you change it here or with the toggle on Home.')}
            </p>
          </div>
          <div>
            <p className="mb-1.5 text-sm text-muted">{L('Look')}</p>
            <Segmented label={L('Look')} value={look} options={GLASS_LEVELS.map((id) => ({ id, label: L(LOOKS[id].label) }))} onChange={setLook} />
            <p className="indic mt-2 text-sm text-muted">{L(LOOKS[look].about)}</p>
          </div>
        </div>
      </Section>
      <SoundsBox />
      <RamSaverBox />
      <LanBox />
      <Section title={L('Privacy & data')} subtitle={L('Everything below is stored only on this computer.')}>
        <p className="text-sm text-fg">
          {L('Data folder:')} <span className="break-all font-mono text-xs">{status?.data_dir ?? '…'}</span>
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
              if (prompt(L('This deletes all conversations, memories, notes, reminders, tasks, contacts, the audit log and the security history. Type ERASE to confirm.')) !== 'ERASE') return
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

/** The sound effects, on or off (backend/effects.py). */
function SoundsBox() {
  const L = useT()
  const [st, setSt] = useState<Sounds | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    api.get<Sounds>('/api/sounds').then(setSt).catch((e) => setErr(e.message))
  }, [])
  const turn = async (on: boolean) => {
    setErr(null)
    try {
      setSt(await api.put<Sounds>('/api/sounds', { on }))
      soundsSwitched(on)
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  return (
    <Section
      title={L('Sounds')}
      subtitle={L('Short sounds when KOCHERLA opens, an alarm or reminder is due, it speaks by itself, something was done or did not work, and when it goes to rest.')}
    >
      {st && (
        <>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" className="accent-teal" checked={st.on} onChange={(e) => void turn(e.target.checked)} />
            {L('Sound effects')}
          </label>
          <p className="indic mt-1 text-xs text-muted">
            {L('Turned off, alarms and reminders still beep, and “Hey Kocherla” keeps its sound.')}
          </p>
          {!Object.keys(st.files).length && (
            <p className="indic mt-2 text-xs text-muted">
              {L('There are no sound files yet. Put your own (alarm.wav, done.wav, …) into this folder:')} <span className="break-all font-mono">{st.folder}</span>
            </p>
          )}
        </>
      )}
      <ErrorText error={err} />
    </Section>
  )
}

interface RamSaver {
  llm_idle_min: number
  choices: number[]
  managed: boolean
  asleep: boolean
  speech_models_running: string[]
}

/** Free the AI model's memory after idle minutes (backend/main.py free_idle_memory). Off by default. */
function RamSaverBox() {
  const L = useT()
  const [st, setSt] = useState<RamSaver | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => {
    api.get<RamSaver>('/api/ram-saver').then(setSt).catch((e) => setErr(e.message))
  }, [])
  const choose = async (m: number) => {
    setErr(null)
    try {
      setSt(await api.put<RamSaver>('/api/ram-saver', { llm_idle_min: m }))
    } catch (e) {
      setErr((e as Error).message)
    }
  }
  return (
    <Section
      title={L('Memory (RAM) saver')}
      subtitle={L('Free the AI model’s memory (about 4 GB) when you have not used KOCHERLA for a while. The next question then waits about 10–20 seconds while the model loads again.')}
    >
      {!st ? (
        <ErrorText error={err} />
      ) : !st.managed ? (
        <p className="indic text-sm text-muted">
          {L('Only available when KOCHERLA starts llama.cpp itself. Ollama already frees its model after 10 idle minutes.')}
        </p>
      ) : (
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            {st.choices.map((m) => (
              <button key={m} className={st.llm_idle_min === m ? 'btn-primary' : 'btn-ghost'} onClick={() => void choose(m)}>
                {m === 0 ? L('Keep loaded') : L('After {m} min', { m })}
              </button>
            ))}
            {st.asleep && <span className="chip border-teal/40 text-teal">{L('model asleep, memory freed')}</span>}
          </div>
          <p className="indic text-xs text-muted">
            {L('Telugu and Hindi speech models load only when you speak those languages, and are freed after 5 unused minutes.')}
          </p>
          <ErrorText error={err} />
        </div>
      )}
    </Section>
  )
}

interface LanDevice {
  id: string
  name: string
  paired_at: number
  last_seen: number
}
interface LanStatus {
  enabled: boolean
  running: boolean
  port: number
  url: string | null
  addresses: string[]
  address_changed: boolean
  error: string | null
  devices: LanDevice[]
  ca_fingerprint: string | null
}

/** Use KOCHERLA from an iPad or phone on the home Wi-Fi (backend/lan). Off by default. */
function LanBox() {
  const L = useT()
  const f = useFmt()
  const [st, setSt] = useState<LanStatus | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [pair, setPair] = useState<{ url: string; qr: string; until: number } | null>(null)
  const [now, setNow] = useState(Date.now())
  const load = () => api.get<LanStatus>('/api/lan/status').then(setSt)
  useEffect(() => {
    load().catch((e) => setErr(e.message))
  }, [])
  // While a QR code is showing, watch for the new device and count down.
  useEffect(() => {
    if (!pair) return
    const before = st?.devices.length ?? 0
    const id = setInterval(() => {
      setNow(Date.now())
      if (Date.now() > pair.until) setPair(null)
      api
        .get<LanStatus>('/api/lan/status')
        .then((x) => {
          setSt(x)
          if (x.devices.length > before) setPair(null)
        })
        .catch(() => {})
    }, 2000)
    return () => clearInterval(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pair])
  const run = async (f: () => Promise<unknown>) => {
    setErr(null)
    setBusy(true)
    try {
      await f()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const errorText = (code: string | null) =>
    !code
      ? null
      : code === 'no_network'
        ? L('This PC is not connected to a home network (Wi-Fi or cable).')
        : code === 'port_busy'
          ? L('Port {p} is used by another program, so sharing could not start.', { p: st?.port ?? 8766 })
          : L('Sharing could not start: {e}', { e: code })
  const left = pair ? Math.max(0, Math.round((pair.until - now) / 1000)) : 0
  return (
    <Section
      title={L('iPad & phone')}
      subtitle={L('Use KOCHERLA from an iPad or phone on the same Wi-Fi. KOCHERLA keeps running on this PC; only devices you pair can connect, over an encrypted connection. Off by default.')}
    >
      {!st ? (
        <ErrorText error={err} />
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center gap-2">
            {st.running ? (
              <span className="chip border-teal/40 text-teal">{L('on')}</span>
            ) : (
              <span className="chip">{L('off')}</span>
            )}
            {st.running && st.url && <code className="select-all text-sm text-fg">{st.url}</code>}
            <button
              className={st.running ? 'btn-ghost' : 'btn-primary'}
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  setPair(null)
                  setSt(await api.put<LanStatus>('/api/lan/enabled', { enabled: !st.running }))
                })
              }
            >
              {st.running ? L('Turn off') : L('Turn on')}
            </button>
            {st.running && (
              <button
                className="btn-ghost"
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    const r = await api.post<{ url: string; qr: string; expires_in: number }>('/api/lan/pair')
                    setNow(Date.now())
                    setPair({ url: r.url, qr: r.qr, until: Date.now() + r.expires_in * 1000 })
                  })
                }
              >
                {L('Pair a device')}
              </button>
            )}
          </div>
          {st.address_changed && (
            <p className="text-sm text-saffron">
              {L('This PC got a new network address.')}{' '}
              <button className="underline" onClick={() => void run(async () => setSt(await api.post<LanStatus>('/api/lan/restart')))}>
                {L('Restart sharing')}
              </button>
            </p>
          )}
          {st.enabled && !st.running && <p className="text-sm text-saffron">{errorText(st.error) ?? L('Sharing is not running.')}</p>}
          {pair && (
            <div className="flex flex-wrap items-start gap-4 rounded-xl border border-line bg-contrast/[0.02] p-3">
              <img src={pair.qr} alt={L('Pairing QR code')} className="h-48 w-48 rounded-lg" />
              <div className="indic max-w-sm space-y-1 text-sm text-muted">
                <p className="text-fg">{L('Scan this with the iPad camera, then press Pair.')}</p>
                <p>{L('If Safari warns that the connection is not private, tap Show Details → visit this website. The page after pairing shows how to trust this PC once, which voice needs.')}</p>
                <p>{L('This code works once and expires in {s} s.', { s: left })}</p>
                <button className="btn-ghost" onClick={() => setPair(null)}>
                  {L('Cancel')}
                </button>
              </div>
            </div>
          )}
          {st.devices.length > 0 && (
            <ul className="divide-y divide-line rounded-xl border border-line">
              {st.devices.map((d) => (
                <li key={d.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
                  <span>
                    <span className="text-fg">{d.name}</span>
                    <span className="ml-2 text-xs text-muted">
                      {L('paired {a} · last used {b}', { a: f.dateTime(d.paired_at), b: f.dateTime(d.last_seen) })}
                    </span>
                  </span>
                  <button
                    className="btn-ghost"
                    disabled={busy}
                    onClick={() =>
                      void run(async () => {
                        if (!confirm(L('Remove {n}? It will be disconnected at once and must pair again to connect.', { n: d.name }))) return
                        setSt(await api.del<LanStatus>(`/api/lan/devices/${d.id}`))
                      })
                    }
                  >
                    {L('Remove')}
                  </button>
                </li>
              ))}
            </ul>
          )}
          <ul className="indic list-inside list-disc space-y-0.5 text-xs text-muted">
            <li>{L('The iPad and this PC must be on the same Wi-Fi, and this PC must be on with KOCHERLA running.')}</li>
            <li>{L('The first time you turn it on, Windows may ask whether to allow network access: allow it on Private networks only.')}</li>
            <li>{L('Commands like “open Notepad” or “what’s on my screen?” act on this PC. Replies play on the iPad.')}</li>
            {st.ca_fingerprint && (
              <li>
                {L('Certificate fingerprint (matches the iPad’s pairing page):')} <code className="text-fg">{st.ca_fingerprint}</code>
              </li>
            )}
          </ul>
          <ErrorText error={err} />
        </div>
      )}
    </Section>
  )
}
