import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type Status } from './lib/api'
import { t, type UiLang } from './lib/i18n'
import { Assistant } from './pages/Assistant'
import { Engines, Models } from './pages/Models'
import { Conversations, MemoryPage } from './pages/Personal'
import { SettingsPage, SystemPage, ToolsPage } from './pages/System'

const NAV = [
  { id: 'assistant', label: 'Voice Assistant', icon: 'M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM5 11a7 7 0 0 0 14 0M12 18v3' },
  { id: 'conversations', label: 'Conversations', icon: 'M4 5h16v11H8l-4 4V5Z' },
  { id: 'memory', label: 'Personal Memory', icon: 'M12 3a7 7 0 0 0-4 12.7V20h8v-4.3A7 7 0 0 0 12 3Z' },
  { id: 'models', label: 'AI Models', icon: 'M4 7l8-4 8 4-8 4-8-4Zm0 5l8 4 8-4M4 17l8 4 8-4' },
  { id: 'engines', label: 'Inference Engines', icon: 'M5 5h14v6H5zM5 13h14v6H5zM8 8h.01M8 16h.01' },
  { id: 'tools', label: 'Tools & Permissions', icon: 'M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7l8-4Z' },
  { id: 'system', label: 'System Resources', icon: 'M4 19V9M10 19V5M16 19v-7M22 19H2' },
  { id: 'settings', label: 'Settings', icon: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14.5 2h-5l-.4 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2l.4 2.6h5l.4-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2Z' },
] as const
type Page = (typeof NAV)[number]['id']

export default function App() {
  const [page, setPage] = useState<Page>(() => (location.hash.slice(1) as Page) || 'assistant')
  const [status, setStatus] = useState<Status | null>(null)
  const [offline, setOffline] = useState(false)
  const [uiLang, setUiLang] = useState<UiLang>(() => (localStorage.getItem('uiLang') as UiLang) || 'en')
  const [theme, setTheme] = useState<'dark' | 'light'>(() => (localStorage.getItem('theme') as 'dark' | 'light') || 'dark')

  const failures = useRef(0)
  const refresh = useCallback(
    () =>
      api
        .get<Status>('/api/status')
        .then((s) => {
          failures.current = 0
          setStatus(s)
          setOffline(false)
        })
        .catch(() => {
          // One failed poll (e.g. the backend auto-reloading) is not an outage.
          failures.current += 1
          if (failures.current >= 2) setOffline(true)
        }),
    [],
  )

  // Poll every 15 s; every 3 s while the service is not answering, so the
  // banner clears quickly once it is back.
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>
    let stopped = false
    const loop = async () => {
      await refresh()
      if (!stopped) timer = setTimeout(loop, failures.current > 0 ? 3000 : 15000)
    }
    void loop()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [refresh])
  useEffect(() => {
    location.hash = page
  }, [page])
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
    localStorage.setItem('theme', theme)
  }, [theme])
  useEffect(() => {
    localStorage.setItem('uiLang', uiLang)
    document.documentElement.lang = uiLang
  }, [uiLang])

  const engineUp = status?.providers.find((p) => p.provider === status.default_provider)?.available

  return (
    <div className="flex h-screen overflow-hidden">
      <nav className="flex w-16 shrink-0 flex-col border-r border-white/5 bg-ink-900/60 md:w-60" aria-label="Main">
        <div className="flex items-center gap-3 px-4 py-5">
          <img src="/favicon.svg" alt="" className="size-8" />
          <div className="hidden md:block">
            <p className="text-sm font-bold tracking-[0.18em]">KOCHERLA AI</p>
            <p className="indic text-[10px] leading-tight text-slate-500">{t('tagline', uiLang)}</p>
          </div>
        </div>
        <ul className="flex-1 space-y-0.5 px-2">
          {NAV.map((n) => (
            <li key={n.id}>
              <button
                onClick={() => setPage(n.id)}
                aria-current={page === n.id ? 'page' : undefined}
                className={`flex w-full items-center gap-3 rounded-xl px-3 py-2 text-sm transition ${
                  page === n.id ? 'bg-white/[0.08] text-white' : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-200'
                }`}
                title={n.label}
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                  <path d={n.icon} />
                </svg>
                <span className="hidden md:inline">{n.label}</span>
              </button>
            </li>
          ))}
        </ul>
        <div className="hidden space-y-2 border-t border-white/5 p-4 text-xs md:block">
          <StatusDot ok={!offline} label={offline ? 'Local service unreachable' : 'Local service running'} />
          <StatusDot ok={!!engineUp} label={engineUp ? `${status?.default_provider} · ${status?.default_model}` : 'Inference engine offline'} />
          <StatusDot ok={!!status?.speech.stt_installed} label={status?.speech.stt_installed ? 'Offline speech ready' : 'Speech model missing'} />
          <p className="pt-1 text-slate-500">Works without internet</p>
          <select className="input !py-1 text-xs" value={uiLang} onChange={(e) => setUiLang(e.target.value as UiLang)} aria-label="Interface language">
            <option value="en">Interface: English</option>
            <option value="te">ఇంటర్‌ఫేస్: తెలుగు</option>
            <option value="hi">इंटरफ़ेस: हिन्दी</option>
          </select>
        </div>
      </nav>

      <main className="min-w-0 flex-1 overflow-y-auto">
        {offline && (
          <div role="alert" className="border-b border-kumkum/30 bg-kumkum/10 px-6 py-2 text-sm text-kumkum">
            Cannot reach the local KOCHERLA service on 127.0.0.1:8765. Start it with <code className="font-mono">scripts\dev.ps1</code>.
          </div>
        )}
        {page === 'assistant' ? (
          <Assistant uiLang={uiLang} status={status} onStatusChange={refresh} />
        ) : (
          <div className="mx-auto max-w-6xl p-6">
            <h1 className="mb-5 text-2xl font-semibold tracking-tight">{NAV.find((n) => n.id === page)?.label}</h1>
            {page === 'conversations' && <Conversations />}
            {page === 'memory' && <MemoryPage onChange={refresh} />}
            {page === 'models' && <Models status={status} onChange={refresh} />}
            {page === 'engines' && <Engines />}
            {page === 'tools' && <ToolsPage />}
            {page === 'system' && <SystemPage />}
            {page === 'settings' && <SettingsPage status={status} theme={theme} setTheme={setTheme} />}
          </div>
        )}
      </main>
    </div>
  )
}

function StatusDot({ ok, label }: { ok: boolean; label: string }) {
  return (
    <p className="flex items-center gap-2 text-slate-400">
      <span className={`size-1.5 shrink-0 rounded-full ${ok ? 'bg-teal' : 'bg-kumkum'}`} />
      <span className="truncate">{label}</span>
    </p>
  )
}
