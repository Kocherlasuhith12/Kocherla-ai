import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from 'react'
import { api, onThisPc, type Reminder, type Status, type Task } from './lib/api'
import { useAssistant } from './lib/assistant'
import { LOOK_KEY, savedLook, type GlassLevel } from './lib/glass'
import { CHOICE_KEY, choiceFor, inForce, moved, nextChange, partNow, savedChoice, settingOf, themeOf, type Choice, type DayPart } from './lib/daytime'
import { onlineParts, placeText, upcoming } from './lib/home'
import { LangProvider, tr, type UiLang } from './lib/i18n'
import { useLocal, type Local } from './lib/local'
import { LookContext } from './lib/look'
import { entryName, entryOf, startPage, TABS, type Page } from './lib/nav'
import { useSecurityStatus, type SecurityStatus } from './lib/security'
import { inApp } from './lib/voice'
import { HomePage } from './pages/Home'
import { Assistant } from './pages/Assistant'
import { Engines, Models } from './pages/Models'
import { Conversations, MemoryPage } from './pages/Personal'
import { SettingsPage, SystemPage, ToolsPage } from './pages/System'
import { TasksPage } from './pages/Tasks'
import { ContactsPage } from './pages/Contacts'
import { RemindersPage } from './pages/Reminders'
import { NotesPage } from './pages/Notes'
import { ExpensesPage } from './pages/Expenses'
import { RoutinesPage } from './pages/Routines'
import { MusicPage } from './pages/Music'
import { MobilePage } from './pages/Mobile'
import { SecurityPage } from './pages/Security'
import { MetalKeeper } from './components/Metal'
import { PlayerBar } from './components/PlayerBar'
import { ReminderAlert } from './components/ReminderAlert'
import { SecurityAlert } from './components/SecurityAlert'
import { Segmented } from './components/Segmented'
import { Sidebar } from './components/Sidebar'
import { Wallpaper } from './components/Wallpaper'

// Room around a page. On a wide window the page scrolls beside the menu; on a narrow one everything scrolls.
const PAGE = 'page-scroll flex flex-1 flex-col px-4 pb-6 pt-6 wide:min-h-0 wide:overflow-y-auto wide:px-11 wide:pb-7 wide:pt-9'

export default function App() {
  const [page, setPage] = useState<Page>(() => startPage(location.hash))
  const [talkSearch, setTalkSearch] = useState('') // from the menu's search field to Conversations
  const [status, setStatus] = useState<Status | null>(null)
  const [offline, setOffline] = useState(false)
  const [uiLang, setUiLang] = useState<UiLang>(() => (localStorage.getItem('uiLang') as UiLang) || 'en')
  const { part, choice, choose } = useDaytime()
  const theme = themeOf(part)
  const [look, setLook] = useState<GlassLevel>(() => savedLook(localStorage.getItem(LOOK_KEY)))
  const [talking, setTalking] = useState(false) // a voice session is open, and speaks alarms by itself (in the app, the pill's always is)
  const shell = useRef<HTMLDivElement>(null)
  const sheet = useRef<HTMLDivElement>(null)

  const failures = useRef(0)
  const loading = useRef(false) // the AI model is still being loaded
  const refresh = useCallback(
    () =>
      api
        .get<Status>('/api/status')
        .then((s) => {
          failures.current = 0
          loading.current = s.providers.some((p) => p.starting)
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

  // Poll every 15 s; every 3 s while the service is not answering or the AI model is
  // loading, so that the page soon shows that it is ready.
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>
    let stopped = false
    const loop = async () => {
      await refresh()
      if (!stopped) timer = setTimeout(loop, failures.current > 0 || loading.current ? 3000 : 15000)
    }
    void loop()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [refresh])
  useEffect(() => {
    location.hash = page
    shell.current?.scrollTo(0, 0)
    sheet.current?.scrollTo(0, 0)
  }, [page])
  useEffect(() => {
    document.documentElement.classList.toggle('dark', theme === 'dark')
  }, [theme])
  useLayoutEffect(() => {
    document.documentElement.dataset.glass = look
  }, [look])
  const chooseLook = (g: GlassLevel) => {
    localStorage.setItem(LOOK_KEY, g)
    setLook(g)
  }
  useEffect(() => {
    localStorage.setItem('uiLang', uiLang)
    document.documentElement.lang = uiLang
  }, [uiLang])

  const engine = status?.providers.find((p) => p.provider === status.default_provider)
  const engineUp = !!engine?.available
  const engineStarting = !engineUp && !!engine?.starting
  const L = (en: string, vars?: Record<string, string | number>) => tr(en, uiLang, vars)
  const { status: security, available: securityHere, refresh: refreshSecurity } = useSecurityStatus()
  const entry = entryOf(page)
  const title = L(entryName(entry))
  const tabs = TABS[entry]?.tabs.map((t) => ({ id: t.id, label: L(t.label) }))

  // Home and the menu's counts read the same lists.
  const tasks = useLocal<Task[]>('/api/tasks?include_done=true', 10000)
  const reminders = useLocal<Reminder[]>('/api/reminders', 10000)
  const counts = {
    tasks: tasks.data?.filter((x) => !x.done).length,
    reminders: reminders.data ? upcoming(reminders.data, Date.now() / 1000).length : undefined,
  }
  // The tooltip on "Nothing leaves it" names what is switched on and does go online.
  const tools = useLocal<NonNullable<Parameters<typeof onlineParts>[0]>>('/api/tools', 60000)
  const music = useLocal<NonNullable<Parameters<typeof onlineParts>[1]>>('/api/music/settings', 60000)
  const spotify = useLocal<NonNullable<Parameters<typeof onlineParts>[2]>>('/api/spotify/status', 60000)

  const sense = useLocal<{ hearing: boolean }>(onThisPc ? '/api/sound-sense' : '', 5000)

  // The menu shows what needs attention.
  const alerts = security?.unseen.length ?? 0
  const notes: { text: string; page?: Page }[] = []
  if (offline) notes.push({ text: L('Local service unreachable') })
  else if (status) {
    if (!engineUp && !engineStarting) notes.push({ text: L('The AI model is not running'), page: 'engines' })
    if (!status.speech.stt_installed) notes.push({ text: L('Speech model missing'), page: 'models' })
    if (status.internet === false) notes.push({ text: L('No internet. KOCHERLA keeps working.') })
  }
  if (security?.stopped) notes.push({ text: L('Automation is stopped'), page: 'security' })
  else if (alerts) notes.push({ text: L('New security alerts: {n}', { n: alerts }), page: 'security' })

  return (
    <LangProvider value={uiLang}>
    <LookContext value={look}>
    <div ref={shell} className="shell relative isolate flex h-dvh flex-col overflow-y-auto wide:flex-row wide:overflow-hidden" data-page={page}>
      {look !== 'solid' && <Wallpaper theme={theme} />}

      <Sidebar
        page={page}
        go={setPage}
        searchTalks={(text) => {
          setTalkSearch(text)
          setPage('conversations')
        }}
        counts={counts}
        notes={notes}
        listening={!offline && !!sense.data?.hearing}
        loading={!status && !offline}
        starting={engineStarting}
        place={placeText(securityHere)}
        online={securityHere ? (onlineParts(tools.data, music.data, spotify.data) ?? []).map((x) => L(x)).join(', ') : ''}
        uiLang={uiLang}
        setUiLang={setUiLang}
      />

      <main className="relative flex min-w-0 flex-1 flex-col wide:min-h-0">
        {offline && (
          <Banner role="alert">
            {L('Cannot reach the local KOCHERLA service on 127.0.0.1:8765. Start it with')} <code className="font-mono">scripts\dev.ps1</code>.
          </Banner>
        )}
        {security?.stopped && (
          <Banner role="status">
            {L('Automation is stopped: KOCHERLA talks with you, but does nothing.')}
            {page !== 'security' && (
              <button className="ml-3 underline underline-offset-2" onClick={() => setPage('security')}>
                {L('Open Security')}
              </button>
            )}
          </Banner>
        )}
        {page === 'home' || page === 'assistant' ? (
          <TalkPages page={page} title={title} uiLang={uiLang} status={status} refresh={refresh} offline={offline} engineUp={engineUp} engineStarting={engineStarting} security={security} tasks={tasks} reminders={reminders} go={setPage} onOpen={setTalking} part={part} setPart={(p) => choose(moved(p, new Date()))} />
        ) : (
          <div ref={sheet} className={PAGE} key={entry}>
            <div className="fade-up mx-auto w-full max-w-[1400px]">
              <h1 className="page-title mb-5">{title}</h1>
              {tabs && (
                <div className="mb-5">
                  <Segmented label={title} value={page} options={tabs} onChange={setPage} />
                </div>
              )}
              {page === 'music' && <MusicPage />}
              {page === 'conversations' && <Conversations key={talkSearch} find={talkSearch} />}
              {page === 'tasks' && <TasksPage />}
              {page === 'reminders' && <RemindersPage />}
              {page === 'notes' && <NotesPage />}
              {page === 'expenses' && <ExpensesPage />}
              {page === 'routines' && <RoutinesPage />}
              {page === 'contacts' && <ContactsPage />}
              {page === 'mobile' && <MobilePage />}
              {page === 'memory' && <MemoryPage onChange={refresh} />}
              {page === 'models' && <Models status={status} onChange={refresh} />}
              {page === 'engines' && <Engines />}
              {page === 'tools' && <ToolsPage />}
              {page === 'security' && <SecurityPage available={securityHere} onChange={() => void refreshSecurity()} onOpenTools={() => setPage('tools')} />}
              {page === 'system' && <SystemPage />}
              {page === 'settings' && <SettingsPage status={status} theme={settingOf(choice)} setTheme={(s) => choose(choiceFor(s))} look={look} setLook={chooseLook} />}
            </div>
          </div>
        )}
      </main>
      {/* Music and Home have the player's buttons on the page itself. */}
      {page !== 'music' && page !== 'home' && <PlayerBar />}

      <div className="pointer-events-none fixed right-3 top-3 z-50 flex w-[344px] max-w-[calc(100vw-1.5rem)] flex-col gap-2" aria-live="assertive">
        <ReminderAlert chime={!talking && !inApp} />
        {page !== 'security' && <SecurityAlert status={security} onSeen={() => void refreshSecurity()} onOpen={() => setPage('security')} />}
      </div>
    </div>
    </LookContext>
    </LangProvider>
  )
}

/** The part of the day that the toggle shows: the clock's, or the one chosen by hand. */
function useDaytime() {
  const [choice, setChoice] = useState<Choice>(() => savedChoice(localStorage.getItem(CHOICE_KEY)))
  const [part, setPart] = useState(() => partNow(choice, new Date()))
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>
    const look = () => {
      const now = new Date()
      setPart(partNow(choice, now))
      if (!inForce(choice, now)) setChoice(null)
      clearTimeout(timer)
      // at the change; at least every minute, because the PC may sleep or its clock may be set
      timer = setTimeout(look, Math.min(nextChange(now).getTime() - now.getTime() + 50, 60000))
    }
    look()
    window.addEventListener('focus', look)
    return () => {
      clearTimeout(timer)
      window.removeEventListener('focus', look)
    }
  }, [choice])
  const choose = (c: Choice) => {
    localStorage.setItem(CHOICE_KEY, JSON.stringify(c))
    setChoice(c)
    setPart(partNow(c, new Date()))
  }
  return { part, choice, choose }
}

function Banner({ role, children }: { role: 'alert' | 'status'; children: ReactNode }) {
  return (
    <div role={role} className="indic mx-4 mt-4 shrink-0 rounded-xl bg-fg px-5 py-2.5 text-sm text-canvas wide:mx-11">
      {children}
    </div>
  )
}

/** Home and the Voice Assistant share one conversation. It ends, and the microphone goes off, when you leave both. */
function TalkPages({
  page,
  title,
  uiLang,
  status,
  refresh,
  onOpen,
  ...home
}: {
  page: 'home' | 'assistant'
  title: string
  uiLang: UiLang
  status: Status | null
  refresh: () => void
  offline: boolean
  engineUp: boolean
  engineStarting: boolean
  security: SecurityStatus | null
  tasks: Local<Task[]>
  reminders: Local<Reminder[]>
  go: (page: Page) => void
  onOpen: (open: boolean) => void
  part: DayPart
  setPart: (part: DayPart) => void
}) {
  const talk = useAssistant({ onPage: page === 'assistant', status, onStatusChange: refresh })
  useEffect(() => {
    onOpen(talk.connected)
    return () => onOpen(false)
  }, [talk.connected, onOpen])
  const theme = themeOf(home.part)
  return (
    <>
      <MetalKeeper theme={theme} />
      {page === 'home' ? (
        <HomePage talk={talk} status={status} {...home} />
      ) : (
        <div className={`${PAGE} gap-3`}>
          <Assistant title={title} talk={talk} uiLang={uiLang} status={status} theme={theme} />
        </div>
      )}
    </>
  )
}
