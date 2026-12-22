import { useCallback, useEffect, useRef, useState } from 'react'
import { api, type Status } from './lib/api'
import { t, type UiLang } from './lib/i18n'
import { Assistant } from './pages/Assistant'
import { Engines, Models } from './pages/Models'
import { Conversations, MemoryPage } from './pages/Personal'
import { SettingsPage, SystemPage, ToolsPage } from './pages/System'
import { TasksPage } from './pages/Tasks'
import { ContactsPage } from './pages/Contacts'

const NAV = [
  { id: 'assistant', label: 'Voice Assistant', icon: 'M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM5 11a7 7 0 0 0 14 0M12 18v3' },
  { id: 'conversations', label: 'Conversations', icon: 'M4 5h16v11H8l-4 4V5Z' },
  { id: 'tasks', label: 'Tasks', icon: 'M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2' },
  { id: 'contacts', label: 'Contacts', icon: 'M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM21 19v-1a4 4 0 0 0-3-3.9M16 3.1a3.5 3.5 0 0 1 0 6.8' },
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
      <nav className="flex w-16 shrink-0 flex-col border-r border-line bg-surface/70 md:w-64" aria-label="Main">
        <div className="flex items-center gap-3 px-4 pb-6 pt-5 md:px-5">
          <img src="/favicon.svg" alt="" className="size-8" />
          <div className="hidden md:block">
            <p className="font-display text-sm font-semibold tracking-[0.22em] text-fg">KOCHERLA AI</p>
            <p className="indic text-[10px] leading-tight text-subtle">{t('tagline', uiLang)}</p>
          </div>
        </div>
        <ul className="flex-1 space-y-1 px-2 md:px-3">
          {NAV.map((n) => (
            <li key={n.id}>
              <button
                onClick={() => setPage(n.id)}
                aria-current={page === n.id ? 'page' : undefined}
                className={`relative flex w-full items-center gap-3 rounded-xl px-3 py-2.5 text-sm transition ${
                  page === n.id
                    ? 'bg-contrast/[0.07] font-medium text-fg'
                    : 'text-muted hover:bg-contrast/[0.04] hover:text-fg'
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
        <div className="hidden space-y-2 border-t border-line p-4 text-xs md:block">
          <StatusDot ok={!offline} label={offline ? 'Local service unreachable' : 'Local service running'} />
          <StatusDot ok={!!engineUp} label={engineUp ? `${status?.default_provider} · ${status?.default_model}` : 'Inference engine offline'} />
          <StatusDot ok={!!status?.speech.stt_installed} label={status?.speech.stt_installed ? 'Offline speech ready' : 'Speech model missing'} />
          <p className="pt-1 text-subtle">Works without internet</p>
          <div className="flex items-center gap-2 pt-1">
          <select className="input !rounded-full !py-1.5 text-xs" value={uiLang} onChange={(e) => setUiLang(e.target.value as UiLang)} aria-label="Interface language">
            <option value="en">Interface: English</option>
            <option value="te">ఇంటర్‌ఫేస్: తెలుగు</option>
            <option value="hi">इंटरफ़ेस: हिन्दी</option>
          </select>
          <ThemeToggle theme={theme} setTheme={setTheme} />
          </div>
        </div>
      </nav>

      <main className="min-w-0 flex-1 overflow-y-auto">
        {offline && (
          <div role="alert" className="border-b border-kumkum/25 bg-kumkum/[0.07] px-6 py-2 text-sm text-kumkum">
            Cannot reach the local KOCHERLA service on 127.0.0.1:8765. Start it with <code className="font-mono">scripts\dev.ps1</code>.
          </div>
        )}
        {page === 'assistant' ? (
          <Assistant uiLang={uiLang} status={status} onStatusChange={refresh} />
        ) : (
          <div className="mx-auto max-w-6xl px-6 py-8">
            <h1 className="font-display mb-6 text-[28px] font-light tracking-tight">{NAV.find((n) => n.id === page)?.label}</h1>
            {page === 'conversations' && <Conversations />}
            {page === 'tasks' && <TasksPage />}
            {page === 'contacts' && <ContactsPage />}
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
    <p className="flex items-center gap-2 text-muted">
      <span className={`size-1.5 shrink-0 rounded-full ${ok ? 'bg-teal' : 'bg-kumkum'}`} />
      <span className="truncate">{label}</span>
    </p>
  )
}

function ThemeToggle({ theme, setTheme }: { theme: 'dark' | 'light'; setTheme: (t: 'dark' | 'light') => void }) {
  const dark = theme === 'dark'
  return (
    <button
      className="btn-ghost !size-8 shrink-0 !p-0"
      onClick={() => setTheme(dark ? 'light' : 'dark')}
      title={dark ? 'Switch to the white theme' : 'Switch to the dark theme'}
      aria-label={dark ? 'Switch to the white theme' : 'Switch to the dark theme'}
    >
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden>
        {dark ? (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </>
        ) : (
          <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z" />
        )}
      </svg>
    </button>
  )
}
