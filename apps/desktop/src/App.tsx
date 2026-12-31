import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { api, type Status } from './lib/api'
import { savedGlass, type GlassLevel } from './lib/glass'
import { LangProvider, t, tr, type UiLang } from './lib/i18n'
import { HomePage } from './pages/Home'
import { Assistant } from './pages/Assistant'
import { Engines, Models } from './pages/Models'
import { Conversations, MemoryPage } from './pages/Personal'
import { SettingsPage, SystemPage, ToolsPage } from './pages/System'
import { TasksPage } from './pages/Tasks'
import { ContactsPage } from './pages/Contacts'
import { RemindersPage } from './pages/Reminders'
import { NotesPage } from './pages/Notes'
import { RoutinesPage } from './pages/Routines'
import { MusicPage } from './pages/Music'
import { MobilePage } from './pages/Mobile'
import { Glass } from './components/Glass'
import { PlayerBar } from './components/PlayerBar'
import { Wallpaper } from './components/Wallpaper'
import { ReminderAlert } from './components/ReminderAlert'
import { SecurityAlert } from './components/SecurityAlert'
import { SecurityPage } from './pages/Security'
import { useSecurityStatus } from './lib/security'

const NAV = [
  { id: 'home', label: 'Home', icon: 'M3 11.5 12 4l9 7.5M5.5 9.8V20h13V9.8M10 20v-5.5h4V20' },
  { id: 'assistant', label: 'Voice Assistant', icon: 'M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3ZM5 11a7 7 0 0 0 14 0M12 18v3' },
  { id: 'music', label: 'Music', icon: 'M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm12-2a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z' },
  { id: 'conversations', label: 'Conversations', icon: 'M4 5h16v11H8l-4 4V5Z' },
  { id: 'tasks', label: 'Tasks', icon: 'M9 6h11M9 12h11M9 18h11M4 6l1 1 2-2M4 12l1 1 2-2M4 18l1 1 2-2' },
  { id: 'reminders', label: 'Reminders & Alarms', icon: 'M12 21a8 8 0 1 0 0-16 8 8 0 0 0 0 16ZM12 9v4l2.5 2M5 3 2 6M19 3l3 3' },
  { id: 'notes', label: 'Notes', icon: 'M14 3H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9l-6-6ZM14 3v6h6M8 13h8M8 17h5' },
  { id: 'routines', label: 'Routines', icon: 'M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4' },
  { id: 'mobile', label: 'Mobile Companion', icon: 'M8 2h8a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2ZM11 18h2' },
  { id: 'contacts', label: 'Contacts', icon: 'M16 19v-1a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v1M9.5 10a3.5 3.5 0 1 0 0-7 3.5 3.5 0 0 0 0 7ZM21 19v-1a4 4 0 0 0-3-3.9M16 3.1a3.5 3.5 0 0 1 0 6.8' },
  { id: 'memory', label: 'Personal Memory', icon: 'M12 3a7 7 0 0 0-4 12.7V20h8v-4.3A7 7 0 0 0 12 3Z' },
  { id: 'models', label: 'AI Models', icon: 'M4 7l8-4 8 4-8 4-8-4Zm0 5l8 4 8-4M4 17l8 4 8-4' },
  { id: 'engines', label: 'Inference Engines', icon: 'M5 5h14v6H5zM5 13h14v6H5zM8 8h.01M8 16h.01' },
  { id: 'tools', label: 'Tools & Permissions', icon: 'M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7l8-4Z' },
  { id: 'security', label: 'Security', icon: 'M7 11h10a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1ZM8.5 11V7.5a3.5 3.5 0 0 1 7 0V11M12 14.5v2' },
  { id: 'system', label: 'System Resources', icon: 'M4 19V9M10 19V5M16 19v-7M22 19H2' },
  { id: 'settings', label: 'Settings', icon: 'M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Zm7.4-3a7.4 7.4 0 0 0-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 0 0-2-1.2L14.5 2h-5l-.4 2.6a7 7 0 0 0-2 1.2l-2.4-1-2 3.4 2 1.6a7.4 7.4 0 0 0 0 2.4l-2 1.6 2 3.4 2.4-1a7 7 0 0 0 2 1.2l.4 2.6h5l.4-2.6a7 7 0 0 0 2-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2Z' },
] as const
type Page = (typeof NAV)[number]['id']

const GROUPS: { title: string; pages: Page[] }[] = [
  { title: 'Everyday', pages: ['home', 'assistant', 'music', 'conversations', 'tasks', 'reminders', 'notes'] },
  { title: 'Connected', pages: ['mobile', 'contacts', 'routines'] },
  { title: 'System', pages: ['memory', 'models', 'engines', 'tools', 'security', 'system', 'settings'] },
]

export default function App() {
  const [page, setPage] = useState<Page>(() => (location.hash.slice(1) as Page) || 'assistant')
  const [status, setStatus] = useState<Status | null>(null)
  const [offline, setOffline] = useState(false)
  const [uiLang, setUiLang] = useState<UiLang>(() => (localStorage.getItem('uiLang') as UiLang) || 'en')
  const [theme, setTheme] = useState<'dark' | 'light'>(() => (localStorage.getItem('theme') as 'dark' | 'light') || 'dark')

  const [glass, setGlass] = useState<GlassLevel>(() => savedGlass(localStorage.getItem('glass'), matchMedia('(prefers-reduced-transparency: reduce)').matches))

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
  useLayoutEffect(() => {
    document.documentElement.dataset.glass = glass
  }, [glass])
  const chooseGlass = (g: GlassLevel) => {
    localStorage.setItem('glass', g) // only a choice is saved, so the default can follow the system
    setGlass(g)
  }
  useEffect(() => {
    localStorage.setItem('uiLang', uiLang)
    document.documentElement.lang = uiLang
  }, [uiLang])

  const engineUp = status?.providers.find((p) => p.provider === status.default_provider)?.available
  const L = (en: string, vars?: Record<string, string | number>) => tr(en, uiLang, vars)
  const { status: security, available: securityHere, refresh: refreshSecurity } = useSecurityStatus()
  const alerts = security?.unseen.length ?? 0
  const title = L(NAV.find((n) => n.id === page)?.label ?? '')

  // The menu shows what needs attention; Home lists everything.
  const problems = [
    offline && L('Local service unreachable'),
    !offline && status && !engineUp && L('Inference engine offline'),
    !offline && status && !status.speech.stt_installed && L('Speech model missing'),
  ].filter((x) => typeof x === 'string')
  const securityNote = security?.stopped ? L('Automation is stopped') : alerts ? L('New security alerts: {n}', { n: alerts }) : null

  // The glass pill that marks the open page slides to it.
  const menu = useRef<HTMLDivElement>(null)
  const pill = useRef<HTMLSpanElement>(null)
  useLayoutEffect(() => {
    const place = () => {
      const b = menu.current?.querySelector<HTMLElement>('[aria-current="page"]')
      if (!b || !pill.current) return
      pill.current.style.height = `${b.offsetHeight}px`
      pill.current.style.transform = `translateY(${b.offsetTop}px)`
    }
    place()
    menu.current?.querySelector('[aria-current="page"]')?.scrollIntoView({ block: 'nearest' })
    const watch = new ResizeObserver(place)
    if (menu.current) watch.observe(menu.current)
    return () => watch.disconnect()
  }, [page, uiLang])

  const banners = (
    <>
      {offline && (
        <div role="alert" className="indic shrink-0 rounded-2xl border border-kumkum/30 bg-kumkum/[0.12] px-5 py-2.5 text-sm text-kumkum">
          {L('Cannot reach the local KOCHERLA service on 127.0.0.1:8765. Start it with')} <code className="font-mono">scripts\dev.ps1</code>.
        </div>
      )}
      {security?.stopped && (
        <div role="status" className="indic flex shrink-0 flex-wrap items-center gap-3 rounded-2xl border border-saffron/30 bg-saffron/[0.12] px-5 py-2.5 text-sm text-saffron">
          {L('Automation is stopped: KOCHERLA talks with you, but does nothing.')}
          {page !== 'security' && (
            <button className="underline" onClick={() => setPage('security')}>
              {L('Open Security')}
            </button>
          )}
        </div>
      )}
    </>
  )

  return (
    <LangProvider value={uiLang}>
    <div className="shell relative h-screen overflow-hidden" data-page={page}>
      {glass !== 'solid' && <Wallpaper theme={theme} />}

      <Glass as="nav" className="fixed inset-y-3 left-3 z-20 flex w-16 flex-col rounded-[28px] md:w-[244px]" aria-label={L('Main')}>
        <div className="flex items-center gap-3 px-4 pb-1.5 pt-3.5 md:px-5">
          <img src="/favicon.svg" alt="" className="size-8" />
          <div className="hidden min-w-0 md:block">
            <p className="font-display text-sm font-semibold tracking-[0.16em] text-fg">KOCHERLA AI</p>
            <p className="indic truncate text-[10px] leading-tight text-muted" title={t('tagline', uiLang)}>{t('tagline', uiLang)}</p>
          </div>
        </div>
        <div className="nav-scroll min-h-0 flex-1 overflow-y-auto px-2 md:px-2.5">
          <div ref={menu} className="relative py-1">
            <span ref={pill} className="nav-pill inset-x-0 rounded-full" aria-hidden />
            {GROUPS.map((g, i) => (
              <div key={g.title} role="group" aria-label={L(g.title)}>
                {i > 0 && <div className="mx-3 my-1.5 border-t border-line md:hidden" />}
                <p className={`indic hidden px-3 pb-0.5 text-[11.5px] text-muted md:block ${i ? 'pt-1.5' : ''}`} aria-hidden>
                  {L(g.title)}
                </p>
                <ul>
                  {g.pages.map((id) => {
                    const n = NAV.find((x) => x.id === id)!
                    return (
                      <li key={id}>
                        <button
                          onClick={() => setPage(id)}
                          aria-current={page === id ? 'page' : undefined}
                          className={`relative flex h-8 w-full items-center gap-3 rounded-full px-3.5 text-sm transition-colors focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-teal ${
                            page === id ? 'font-semibold text-fg' : 'text-muted hover:text-fg'
                          }`}
                          title={L(n.label)}
                        >
                          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden className="shrink-0">
                            <path d={n.icon} />
                          </svg>
                          <span className="indic hidden truncate md:inline">{L(n.label)}</span>
                        </button>
                      </li>
                    )
                  })}
                </ul>
              </div>
            ))}
          </div>
        </div>
        <div className="hidden space-y-2 border-t border-line px-4 pb-3.5 pt-2.5 text-xs md:block">
          {problems.map((p) => (
            <StatusDot key={p} ok={false} label={p} />
          ))}
          {securityNote && (
            <button className="block max-w-full text-left hover:underline" onClick={() => setPage('security')}>
              <StatusDot ok={false} label={securityNote} />
            </button>
          )}
          {!problems.length && !securityNote && (status ? <StatusDot ok label={L('Everything is ready')} /> : <p className="text-muted">{L('Loading…')}</p>)}
          <div className="flex items-center gap-2">
            <select className="input !rounded-full !py-1.5 text-xs" value={uiLang} onChange={(e) => setUiLang(e.target.value as UiLang)} aria-label="Interface language">
              <option value="en">Interface: English</option>
              <option value="te">ఇంటర్‌ఫేస్: తెలుగు</option>
              <option value="hi">इंटरफ़ेस: हिन्दी</option>
            </select>
            <ThemeToggle theme={theme} setTheme={setTheme} L={L} />
          </div>
        </div>
      </Glass>

      <Glass as="header" className="glass-title fixed left-[88px] top-3 z-20 flex h-12 max-w-[calc(100%-6.5rem)] items-center rounded-full px-5 md:left-[268px]">
        <h1 className="indic font-display truncate text-lg font-medium tracking-tight">{title}</h1>
      </Glass>

      <main className="page-scroll absolute inset-0 flex flex-col gap-3 overflow-y-auto pb-6 pl-[88px] pr-3 pt-[72px] md:pl-[268px]">
        {banners}
        {page === 'assistant' ? (
          <Assistant uiLang={uiLang} status={status} onStatusChange={refresh} />
        ) : (
          <div className="fade-up w-full max-w-[1400px]" key={page}>
            {page === 'home' && <HomePage status={status} offline={offline} engineUp={!!engineUp} security={security} go={setPage} />}
            {page === 'music' && <MusicPage />}
            {page === 'conversations' && <Conversations />}
            {page === 'tasks' && <TasksPage />}
            {page === 'reminders' && <RemindersPage />}
            {page === 'notes' && <NotesPage />}
            {page === 'routines' && <RoutinesPage />}
            {page === 'contacts' && <ContactsPage />}
            {page === 'mobile' && <MobilePage />}
            {page === 'memory' && <MemoryPage onChange={refresh} />}
            {page === 'models' && <Models status={status} onChange={refresh} />}
            {page === 'engines' && <Engines />}
            {page === 'tools' && <ToolsPage />}
            {page === 'security' && <SecurityPage available={securityHere} onChange={() => void refreshSecurity()} onOpenTools={() => setPage('tools')} />}
            {page === 'system' && <SystemPage />}
            {page === 'settings' && <SettingsPage status={status} theme={theme} setTheme={setTheme} glass={glass} setGlass={chooseGlass} />}
          </div>
        )}
      </main>
      {/* Music and Home have the player's buttons on the page itself. */}
      {page !== 'music' && page !== 'home' && <PlayerBar />}

      {/* The Voice Assistant page speaks alarms itself; elsewhere a chime draws attention to the alert. */}
      <div className="pointer-events-none fixed right-3 top-3 z-50 flex w-[344px] max-w-[calc(100vw-1.5rem)] flex-col gap-2" aria-live="assertive">
        <ReminderAlert chime={page !== 'assistant'} />
        {page !== 'security' && <SecurityAlert status={security} onSeen={() => void refreshSecurity()} onOpen={() => setPage('security')} />}
      </div>
    </div>
    </LangProvider>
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

function ThemeToggle({ theme, setTheme, L }: { theme: 'dark' | 'light'; setTheme: (t: 'dark' | 'light') => void; L: (s: string) => string }) {
  const dark = theme === 'dark'
  const label = dark ? L('Switch to the white theme') : L('Switch to the dark theme')
  return (
    <button
      className="btn-ghost !size-8 shrink-0 !p-0"
      onClick={() => setTheme(dark ? 'light' : 'dark')}
      title={label}
      aria-label={label}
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
