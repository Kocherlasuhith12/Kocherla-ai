import { useEffect, useState } from 'react'
import { api, fmtTime, type Status } from '../lib/api'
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

const NA = <span className="text-sm font-normal text-subtle">not measured</span>

export function SystemPage() {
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
  const block = (k: string) => m?.[k] as StatBlock
  const fmt = (b: StatBlock, unit = 's') => (b ? `${b.median}${unit}` : NA)
  return (
    <div className="space-y-6">
      <ErrorText error={err} />
      <Section title="This computer" subtitle="Live values, refreshed every 2 seconds.">
        {!s ? (
          <Empty>Measuring…</Empty>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
              <Stat label="CPU" value={`${s.cpu_percent.toFixed(0)}%`} />
              <Stat label="RAM used" value={`${s.ram_used_percent.toFixed(0)}%`} hint={`${s.ram_total_gb} GB total`} />
              <Stat label="RAM free" value={`${s.ram_available_gb} GB`} />
              <Stat label="Battery" value={s.battery_percent != null ? `${s.battery_percent}%${s.plugged_in ? ' ⚡' : ''}` : NA} />
              <Stat label="KOCHERLA process" value={`${s.kocherla_rss_mb} MB`} hint="Includes loaded speech models" />
              <Stat label="Inference engine" value={s.inference_engine_rss_mb != null ? `${(s.inference_engine_rss_mb / 1024).toFixed(2)} GB` : NA} hint="Resident memory of Ollama / llama.cpp processes" />
              <Stat label="iGPU" value={NA} hint={s.gpu.reason} />
              <Stat label="Speech models loaded" value={s.stt_loaded.length ? s.stt_loaded.join(', ') : 'none'} />
            </div>
            <div className="mt-4 flex h-16 items-end gap-1" aria-label="Per-core CPU usage">
              {s.cpu_per_core.map((c, i) => (
                <div key={i} className="flex-1 rounded-t bg-gradient-to-t from-teal/40 to-saffron/80" style={{ height: `${Math.max(3, c)}%` }} title={`core ${i}: ${c}%`} />
              ))}
            </div>
            <p className="mt-3 text-xs text-subtle">
              Loaded LLMs:{' '}
              {s.inference.loaded?.length
                ? s.inference.loaded.map((l) => `${l.model} (ctx ${l.context}, unloads ${new Date(l.expires_at).toLocaleTimeString()})`).join('; ')
                : 'none'}
            </p>
          </>
        )}
      </Section>
      <Section title="Voice pipeline latency" subtitle={`Medians over the last ${m?.turns ?? 0} measured turns. Nothing is shown until something has been measured.`}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Speech → text" value={fmt(block('stt_s'))} hint="Whisper processing time" />
          <Stat label="STT real-time factor" value={fmt(block('stt_rtf'), '×')} />
          <Stat label="LLM first token" value={fmt(block('llm_ttft_s'))} />
          <Stat label="Tokens / second" value={fmt(block('tokens_per_s'), '')} />
          <Stat label="End of speech → first audio" value={fmt(block('first_audio_s'))} />
          <Stat label="TTS real-time factor" value={fmt(block('tts_rtf'), '×')} />
          <Stat label="Whole turn" value={fmt(block('turn_s'))} />
        </div>
      </Section>
      <Section title="Recent errors">
        {!m?.errors.length ? (
          <Empty>No errors recorded.</Empty>
        ) : (
          <ul className="space-y-1 text-sm">
            {m.errors.map((e, i) => (
              <li key={i} className="text-kumkum">
                <span className="text-subtle">{fmtTime(e.ts)} · {e.where}:</span> {e.message}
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
}
type ToolsPatch = Partial<Omit<ToolsInfo, 'youtube_api_key_set'>> & { youtube_api_key?: string }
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

export function ToolsPage() {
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
  return (
    <div className="space-y-6">
      <ErrorText error={err} />
      <Section title="Permissions" subtitle="KOCHERLA cannot run shell commands. It can only use the tools below, inside the limits you set here.">
        {info && (
          <div className="grid gap-6 md:grid-cols-2">
            <div>
              <p className="label mb-2">Applications it may open</p>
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
              <p className="label mb-2">Folders it may search and organise</p>
              {info.approved_folders.length === 0 && <p className="text-sm text-subtle">No folders approved.</p>}
              {info.approved_folders.map((f) => (
                <div key={f} className="flex items-center justify-between gap-2 py-1 text-sm">
                  <span className="truncate font-mono text-xs">{f}</span>
                  <button className="btn-ghost !px-2 !py-0.5 text-xs" onClick={() => save({ approved_folders: info.approved_folders.filter((x) => x !== f) })}>
                    Remove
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
                <input className="input" placeholder="C:\Users\you\Documents\Notes" value={folder} onChange={(e) => setFolder(e.target.value)} aria-label="Folder path" />
                <button className="btn-ghost">Approve</button>
              </form>
            </div>
          </div>
        )}
        {info && (
          <div className="mt-5 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="accent-teal"
                checked={info.weather_enabled}
                onChange={(e) => save({ weather_enabled: e.target.checked })}
              />
              Live weather <span className="chip border-saffron/40 text-saffron">uses the internet</span>
            </label>
            <p className="mt-1 text-xs text-muted">
              Ask “weather in Hyderabad”, “హైదరాబాద్ వాతావరణం” or “दिल्ली का मौसम”. Only the city name is sent, to Open-Meteo
              (free, no account). Everything else in KOCHERLA stays offline. Weather data by{' '}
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
              <input
                type="checkbox"
                className="accent-teal"
                checked={info.web_search_enabled}
                onChange={(e) => save({ web_search_enabled: e.target.checked })}
              />
              Web search <span className="chip border-saffron/40 text-saffron">uses the internet</span>
            </label>
            <p className="mt-1 text-xs text-muted">
              Only when you ask: “search the web for Chandrayaan 3”, “చార్మినార్ గురించి వెతుకు”, “ताजमहल के बारे में खोजो”. Only
              the search words are sent, to Wikipedia and DuckDuckGo Instant Answers (free, no account). The local model then
              answers from the results. Good for facts; for today’s headlines use News below. Wikipedia text is CC BY-SA 4.0.
            </p>
          </div>
        )}
        {info && (
          <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="accent-teal" checked={info.news_enabled} onChange={(e) => save({ news_enabled: e.target.checked })} />
              News headlines <span className="chip border-saffron/40 text-saffron">uses the internet</span>
            </label>
            <p className="mt-1 text-xs text-muted">
              Only when you ask: “what’s the news”, “cricket news”, “తాజా వార్తలు చెప్పు”, “आज की खबरें सुनाओ”. Reads the top
              headlines as published, from the public Google News feed (BBC News if it cannot be reached), with links in the chat.
              Only the topic words and the language are sent. Free, no account; for personal, non-commercial use.
            </p>
          </div>
        )}
        {info && (
          <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
            <p className="flex items-center gap-2 text-sm">
              YouTube playback <span className="chip">optional key</span>
              {info.youtube_api_key_set && <span className="chip border-teal/40 text-teal">key saved</span>}
            </p>
            <p className="mt-1 text-xs text-muted">
              “Play Shape of You on YouTube” opens the first video in your browser when you add your own free YouTube Data API key
              (Google Cloud console → enable “YouTube Data API v3” → Credentials → API key; about 100 plays a day for free). Without
              a key, KOCHERLA opens the search results instead. The key stays on this computer and is never shown again.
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
                placeholder={info.youtube_api_key_set ? 'Replace the saved key' : 'Paste your YouTube API key'}
                value={ytKey}
                onChange={(e) => setYtKey(e.target.value)}
                aria-label="YouTube API key"
              />
              <button className="btn-ghost" disabled={!ytKey.trim()}>
                Save
              </button>
              {info.youtube_api_key_set && (
                <button type="button" className="btn-ghost" onClick={() => save({ youtube_api_key: '' })}>
                  Remove
                </button>
              )}
            </form>
          </div>
        )}
        {info && (
          <div className="mt-5 flex flex-wrap gap-2">
            {info.tools.map((t) => (
              <span key={t.name} className={`chip ${t.requires_confirmation ? 'border-saffron/40 text-saffron' : ''}`} title={t.description}>
                {t.name}
                {t.requires_confirmation && ' · asks first'}
              </span>
            ))}
          </div>
        )}
      </Section>
      <Section title="Audit log" subtitle="Every tool request, confirmation and result." action={<button className="btn-ghost text-xs" onClick={load}>Refresh</button>}>
        {audit.length === 0 ? (
          <Empty>No tool activity yet.</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="text-muted">
                <tr>
                  <th className="py-1.5 pr-3">Time</th>
                  <th className="pr-3">Tool</th>
                  <th className="pr-3">From</th>
                  <th className="pr-3">Status</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {audit.map((a) => (
                  <tr key={a.id} className="border-t border-line align-top">
                    <td className="whitespace-nowrap py-1.5 pr-3 text-subtle">{fmtTime(a.ts)}</td>
                    <td className="pr-3 font-medium">{a.tool}</td>
                    <td className="pr-3">{a.origin}</td>
                    <td className={`pr-3 ${a.status === 'ok' ? 'text-teal' : a.status === 'error' ? 'text-kumkum' : 'text-saffron'}`}>{a.status}</td>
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
  const [msg, setMsg] = useState<string | null>(null)
  return (
    <div className="space-y-6">
      <Section title="Appearance">
        <div className="flex gap-2">
          {(['dark', 'light'] as const).map((t) => (
            <button key={t} className={theme === t ? 'btn-primary' : 'btn-ghost'} onClick={() => setTheme(t)}>
              {t === 'dark' ? 'Dark' : 'Light'}
            </button>
          ))}
        </div>
      </Section>
      <Section title="Privacy & data" subtitle="Everything below is stored only on this computer.">
        <p className="text-sm text-fg">
          Data folder: <span className="font-mono text-xs">{status?.data_dir ?? '…'}</span>
        </p>
        <ul className="mt-3 list-inside list-disc space-y-1 text-sm text-muted">
          <li>No account, no telemetry, no cloud inference.</li>
          <li>Microphone audio is processed in memory and never saved.</li>
          <li>Internet is used only when you press a Download button.</li>
        </ul>
        <div className="mt-4 flex flex-wrap gap-2">
          <a className="btn-ghost" href="/api/privacy/export" download>
            Export my data (JSON)
          </a>
          <button
            className="btn-danger"
            onClick={async () => {
              if (prompt('This deletes all conversations, memories, notes, reminders and the audit log. Type ERASE to confirm.') !== 'ERASE') return
              await api.post('/api/privacy/erase?confirm=ERASE')
              setMsg('All local data was erased.')
            }}
          >
            Erase all my data
          </button>
        </div>
        {msg && <p className="mt-2 text-sm text-teal">{msg}</p>}
      </Section>
      <Section title="Open WebUI workbench" subtitle="Optional prototyping workbench for text chat, documents (RAG) and model experiments. Runs separately; see integrations/openwebui/README.md.">
        <a className="btn-ghost" href="http://127.0.0.1:3000" target="_blank" rel="noreferrer">
          Open workbench ↗
        </a>
      </Section>
    </div>
  )
}
