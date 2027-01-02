import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { ThinkingOrb } from 'thinking-orbs'
import { playWakeChime, preloadWakeSound, wakeBands } from '../lib/chime'
import { api } from '../lib/api'
import { after, CLOSERS, finished, started, type CheckItem, type CheckResult, type CloseResult, type Report } from '../lib/checkup'
import { click } from '../lib/sfx'
import { VoiceClient, type VoiceEvent, type VoiceState } from '../lib/voice'
import { Beam } from '../components/Beam'
import { EmailCard, type EmailDraft } from '../components/EmailCard'
import { FireOrb, FireWave, type Sense } from '../components/Fire'
import { Metal } from '../components/Metal'
import { Checks, UnusedApps } from '../components/SystemCheck'

// Load the user's own wake sound (if any) before the first "Hey Kocherla".
preloadWakeSound()

// The desktop overlay (#overlay), in its own transparent, always-on-top window at the top centre
// of the screen. The desktop app sizes that window to whatever this page shows:
//   hidden  - nothing (background listening off, nothing going on)
//   notch   - a small pill hanging from the top edge while it listens for "Hey Kocherla" or, with the
//             main window out of the way, for the doorbell (it is the "microphone is on" indicator)
//   open    - the card: what you said, the answer, and a box to type in
// It listens for the wake phrase only while "Listen for Hey Kocherla in the background" is on and
// the main KOCHERLA window is hidden or minimised. Holding Ctrl+Alt (watched by the desktop app)
// is push-to-talk at any time. Called by name it stays awake until "take rest": the card folds up when
// it is quiet, the pill goes on listening, also after the main window was opened (unless that one can). In an ordinary browser tab it shows the card and never opens the mic.

type Invoke = (cmd: string, args?: Record<string, unknown>) => Promise<unknown>
const tauri = (window as unknown as { __TAURI_INTERNALS__?: { invoke: Invoke } }).__TAURI_INTERNALS__
const invoke: Invoke = (cmd, args) => (tauri ? tauri.invoke(cmd, args) : Promise.resolve(null))

const HIDE_AFTER_MS = 8000
const HIDE_NOTE_MS = 12000 // a notification that is only shown
const HIDE_AWAKE_MS = 16000 // as long as before: 8 s to answer back, then 8 s more
const HIDE_CHECK_MS = 60000 // a system check with apps to look through
const POLL_MS = 3000

declare global {
  interface Window {
    __kocherlaPtt?: (down: boolean) => void
  }
}

export function Overlay() {
  const [state, setState] = useState<VoiceState>('off')
  const [micOn, setMicOn] = useState(false)
  const [awake, setAwake] = useState(false)
  const awakeRef = useRef(false)
  const front = useRef(false) // the service knows that this window is the one to answer
  const told = useRef<boolean | null>(null) // what the service was last told: is the main window on the screen?
  const [background, setBackground] = useState(false)
  const [room, setRoom] = useState(false) // Sound Sense listens, all the time
  const [away, setAway] = useState(false) // the main window is hidden or minimised
  const [open, setOpen] = useState(!tauri)
  const [heard, setHeard] = useState('')
  const [reply, setReply] = useState('')
  const [confirm, setConfirm] = useState<string | null>(null)
  const [canReply, setCanReply] = useState(false) // what is shown is a message that “reply …” answers
  const [report, setReport] = useState<Report | null>(null) // the system check
  const [closingApps, setClosingApps] = useState(false)
  const reportRef = useRef(report)
  const aboutCheck = useRef(false) // what is said now belongs to it
  const [typed, setTyped] = useState('')
  const [draft, setDraft] = useState<EmailDraft | null>(null)
  const draftRef = useRef(draft)
  const client = useRef<VoiceClient | null>(null)
  const openRef = useRef(open)
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const box = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const level = useRef(0)
  const live = useRef({ state })
  const ptt = useRef({ want: false, started: false })

  useEffect(() => {
    openRef.current = open
    draftRef.current = draft
    reportRef.current = report
    live.current = { state }
  })

  // A see-through page on the dark palette, whatever theme the main window uses.
  useEffect(() => {
    document.documentElement.classList.add('dark')
    for (const el of [document.documentElement, document.body]) {
      el.style.background = 'transparent'
      el.style.margin = '0'
      el.style.overflow = 'hidden'
    }
    document.title = 'KOCHERLA AI overlay'
  }, [])

  const cancelHide = () => {
    if (hideTimer.current) clearTimeout(hideTimer.current)
    hideTimer.current = null
  }

  // Closing plays the card's fold-back into the pill (ov-close, 280 ms) before it goes.
  const [closing, setClosing] = useState(false)
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const collapse = useCallback(() => {
    cancelHide()
    if (!tauri || closeTimer.current) return
    const done = () => {
      closeTimer.current = null
      setClosing(false)
      setOpen(false)
      setConfirm(null)
      setTyped('')
      setDraft(null)
      setReport(null)
    }
    if (!openRef.current) return done()
    setClosing(true)
    closeTimer.current = setTimeout(done, 280)
  }, [])

  const scheduleHide = useCallback((after = HIDE_AFTER_MS) => {
    cancelHide()
    hideTimer.current = setTimeout(() => {
      // keep it open while the user is typing in it, or has a draft to check
      if (document.activeElement === input.current && input.current?.value) return
      if (draftRef.current) return
      collapse()
    }, reportRef.current?.apps.length ? Math.max(after, HIDE_CHECK_MS) : after)
  }, [collapse])

  // The wake intro's animation: a light sweep and a burst, timed to the sound's length; the orb
  // and the wave follow the sound itself (see sense).
  const [intro, setIntro] = useState<{ key: number; secs: number } | null>(null)
  useEffect(() => {
    if (!intro) return
    const t = setTimeout(() => setIntro(null), intro.secs * 1000 + 200)
    return () => clearTimeout(t)
  }, [intro])

  const expand = () => {
    cancelHide()
    if (closeTimer.current) {
      clearTimeout(closeTimer.current)
      closeTimer.current = null
      setClosing(false)
    }
    setOpen(true)
  }

  const onEvent = useCallback(
    (e: VoiceEvent) => {
      switch (e.type) {
        case 'state': {
          const s = e.state as VoiceState
          setState(s)
          awakeRef.current = !!e.awake
          setAwake(!!e.awake)
          if (s === 'idle') {
            if (openRef.current) scheduleHide()
          } else if (s === 'listening' && e.awake) {
            if (openRef.current) scheduleHide(HIDE_AWAKE_MS)
          } else if (s !== 'off') cancelHide()
          break
        }
        case 'vad': // not while they are speaking
          if (!awakeRef.current || !openRef.current) break
          if (e.speaking) cancelHide()
          else scheduleHide(HIDE_AWAKE_MS)
          break
        case 'wake': {
          // Only open the card: what it shows (an email draft above all) stays until a new
          // request replaces it, so a stray wake (a TV, a word that sounds alike) wipes nothing.
          const secs = playWakeChime()
          // No reply audio over the intro; when the intro is the acknowledgement, say when it ends.
          client.current?.holdPlayback(secs)
          if (e.ack === 'sound') setTimeout(() => client.current?.soundDone(), secs * 1000)
          setIntro({ key: Date.now(), secs: Math.max(secs, 0.6) })
          expand()
          break
        }
        case 'greeting':
          // spoken after the wake intro; a new request replaces it
          setHeard('')
          setReply(e.text as string)
          setCanReply(false)
          setReport(null)
          expand()
          break
        case 'transcript':
          setHeard(e.text as string)
          setReply('')
          setCanReply(false)
          setDraft(null)
          setConfirm(null)
          aboutCheck.current = false
          expand()
          break
        case 'system_check': {
          const { order, item, text } = e as unknown as { order?: string[]; item?: CheckItem; text?: string }
          aboutCheck.current = true
          setClosingApps(false)
          if (order) {
            setReport(started(order))
            setReply(text ?? '')
          } else if (item) setReport((r) => r && { ...r, checks: [...r.checks, item] })
          break
        }
        case 'assistant_delta':
          if (!aboutCheck.current) setReport(null) // the answer to something else
          setReply((r) => r + (e.text as string))
          break
        case 'notice':
          // New notifications on the phone: read out, or only shown when the phone is silent. Alerts ("Battery at
          // 15 percent"). An email draft stays.
          if ((e.key !== 'phone_note' && e.key !== 'alert') || draftRef.current) break
          setHeard('')
          setReply(e.message as string)
          setReport(null)
          setCanReply(e.reply === true)
          setConfirm(null)
          expand()
          scheduleHide(HIDE_NOTE_MS) // not while it is being read out: see 'state'
          break
        case 'email_draft':
          setDraft({ to: e.to as string, name: e.name as string, subject: e.subject as string, body: e.body as string })
          expand()
          break
        case 'confirm_required':
          setClosingApps(false)
          if (CLOSERS.includes(e.tool as string)) aboutCheck.current = true // its own buttons ask
          else setConfirm(e.summary as string)
          break
        case 'tool': {
          const r = e.result as { status: string; tool?: string; result?: unknown }
          if (r.status !== 'needs_confirmation') setConfirm(null)
          setClosingApps(false)
          const did = r.status === 'ok' || r.status === 'unverified'
          if (r.tool === 'system_check' && did) {
            setReport(finished(r.result as CheckResult))
            setReply('')
          } else if (r.tool && CLOSERS.includes(r.tool) && did) {
            aboutCheck.current = true
            setReport((old) => old && after(old, r.result as CloseResult))
            setReply('')
          } else if (r.tool && CLOSERS.includes(r.tool) && r.status === 'declined') setReport(null)
          break
        }
        case 'connected':
          setState('idle')
          front.current = false
          told.current = null
          client.current?.configure({ wake_enabled: true, wake_sound: true })
          break
        case 'disconnected':
          setState('off')
          awakeRef.current = false
          setAwake(false)
          break
      }
    },
    [scheduleHide],
  )

  useEffect(() => {
    const c = new VoiceClient({ onEvent, onLevel: (v) => (level.current = v), onMicChange: setMicOn, hearsRoom: !!tauri, onRoomChange: setRoom })
    client.current = c
    c.connect().catch(() => {})
    if (!tauri) return () => c.close()
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    // Listen for the wake phrase only while the user allows it and the main window is out of the
    // way (the main window has its own microphone button, so the two never listen at once).
    const tick = async () => {
      try {
        const [cfg, mainVisible] = await Promise.all([
          api.get<{ background_wake: boolean; quit?: boolean }>('/api/desktop/overlay'),
          invoke('main_visible'),
        ])
        if (cfg.quit) {
          await invoke('quit_app') // "Close KOCHERLA" by voice
          return
        }
        setBackground(cfg.background_wake)
        setAway(mainVisible === false)
        await invoke('set_background', { on: cfg.background_wake })
        if (c.connected && told.current !== (mainVisible !== false)) {
          // new notifications of the phone are shown here, or in the main window when that is open
          told.current = mainVisible !== false
          c.send({ type: 'overlay', main_visible: told.current })
        }
        const want = cfg.background_wake && mainVisible === false
        if (want && !c.micOn) {
          await c.startMic()
          c.configure({ wake_enabled: true, wake_sound: true })
        }
        if (want && !front.current) c.send({ type: 'mic', on: true, front: true })
        else if (!want && (front.current || awakeRef.current) && !ptt.current.want) c.send({ type: 'hand_over' })
        if (want || !ptt.current.want) front.current = want
        if (!want && c.micOn && !openRef.current && !ptt.current.want && !(awakeRef.current && cfg.background_wake)) c.stopMic()
      } catch {
        // backend restarting or microphone unavailable: try again on the next tick
      }
      if (!stopped) timer = setTimeout(tick, POLL_MS)
    }
    void tick()

    // Hold Ctrl+Alt to talk: the desktop app calls this on press and on release.
    window.__kocherlaPtt = (down: boolean) => {
      const p = ptt.current
      if (down) {
        p.want = true
        expand()
        void (async () => {
          try {
            if (!c.micOn) {
              await c.startMic()
              c.configure({ wake_enabled: true, wake_sound: true })
            }
            if (p.want && !p.started) {
              p.started = true
              c.pttStart()
            }
          } catch {
            p.want = false
          }
        })()
      } else {
        p.want = false
        if (p.started) {
          p.started = false
          c.pttEnd()
        }
      }
    }
    return () => {
      stopped = true
      clearTimeout(timer)
      delete window.__kocherlaPtt
      c.close()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [onEvent])

  // What the orb, its ring and the wave follow: the wake sound while it plays, the microphone while
  // listening, the answer's voice while speaking.
  const sense = useCallback<Sense>(() => {
    const bands = wakeBands(5)
    if (bands) return { mood: 'speaking', level: bands.reduce((a, b) => a + b, 0) / bands.length }
    const s = live.current.state
    if (s === 'listening' || ptt.current.started) return { mood: 'listening', level: level.current * 7 }
    if (s === 'speaking') return { mood: 'speaking', level: (client.current?.outputLevel() ?? 0) * 6 }
    return { mood: s === 'thinking' ? 'thinking' : 'idle', level: 0 }
  }, [])

  const forName = micOn && background
  const mode: 'hidden' | 'notch' | 'open' = open ? 'open' : forName || (room && away) ? 'notch' : 'hidden'

  // Tell the desktop app how big the window must be (it centres it at the top of the screen).
  useLayoutEffect(() => {
    const el = box.current
    if (!el) return
    const send = () => {
      // Layout size, not getBoundingClientRect: the open/close animation scales the card.
      void invoke('overlay_layout', { width: el.offsetWidth, height: el.offsetHeight, visible: mode !== 'hidden' })
    }
    send()
    const ro = new ResizeObserver(send)
    ro.observe(el)
    return () => ro.disconnect()
  }, [mode])

  useEffect(() => {
    if (open) setTimeout(() => input.current?.scrollIntoView({ block: 'nearest' }), 0)
  }, [open])

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      client.current?.interrupt()
      collapse()
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [collapse])

  const stop = () => {
    client.current?.interrupt()
    collapse()
  }

  const openApp = () => {
    collapse()
    void invoke('open_main')
  }

  /** The buttons of the system check: the same as saying it. */
  const apps = (act: 'close' | 'end' | 'keep', names: string[] = []) => {
    click()
    cancelHide()
    if (act === 'keep') setReport(null)
    else setClosingApps(true)
    setHeard('')
    setReply('')
    client.current?.send({ type: 'apps', do: act, apps: names })
  }

  const send = () => {
    const text = typed.trim()
    if (!text) return input.current?.focus()
    setTyped('')
    setHeard(text)
    setReply('')
    cancelHide()
    click()
    client.current?.sendText(text)
  }

  if (mode !== 'open') {
    return (
      <div ref={box} className="inline-block">
        {mode === 'notch' && (
          <button
            onClick={() => {
              expand()
              setTimeout(() => input.current?.focus(), 50)
            }}
            title={
              awake
                ? 'KOCHERLA is awake. Say “take rest” when you don’t need it'
                : `KOCHERLA is listening for ${[forName && '“Hey Kocherla”', room && 'the doorbell and the cooker'].filter(Boolean).join(', ')}`
            }
            className="ov-pill flex h-[38px] w-[200px] items-center justify-center gap-1.5 overflow-hidden rounded-b-2xl border border-t-0 border-line bg-canvas transition-transform duration-200 ease-out hover:scale-[1.04] active:scale-95"
          >
            <FireOrb size={38} orb={6.6} ring={12.2} sense={sense} />
            <FireWave width={100} height={24} sense={sense} />
          </button>
        )}
      </div>
    )
  }

  return (
    <div ref={box} className="inline-block">
      <div className={`${closing ? 'ov-close' : 'ov-open'} ov-card relative w-[600px] origin-top overflow-hidden rounded-b-[32px] border border-t-0 border-line bg-canvas p-3.5 pt-3 text-fg`}>
        {intro && (
          <>
            {/* a band of fire light sweeping across the card, and a glow rising from the top edge */}
            <span key={`s${intro.key}`} aria-hidden className="ov-sweep" style={{ animationDuration: `${intro.secs}s` }} />
            <span key={`g${intro.key}`} aria-hidden className="ov-glow" style={{ animationDuration: `${intro.secs}s` }} />
          </>
        )}
        <div className="flex h-[60px] items-center justify-between">
          <button onClick={openApp} title="Open KOCHERLA" aria-label="Open KOCHERLA" className="ring-focus relative -ml-0.5 grid size-[60px] place-items-center rounded-full transition-transform duration-200 hover:scale-105 active:scale-95">
            {intro && <span key={intro.key} aria-hidden className="ov-burst" style={{ animationDuration: `${intro.secs}s` }} />}
            <span className="-m-1">
              <FireOrb size={68} orb={11.5} ring={21} sense={sense} />
            </span>
          </button>
          <span className="pointer-events-none absolute left-1/2 -translate-x-1/2">
            <FireWave width={270} height={40} sense={sense} />
          </span>
          <button onClick={stop} title="Stop (Esc)" aria-label="Stop" className="ring-focus mr-1.5 grid size-11 place-items-center rounded-full border border-line bg-contrast/[0.04] transition duration-200 hover:bg-contrast/10 active:scale-90">
            <span className="size-[13px] rounded-[3.5px] bg-fg/90" />
          </button>
        </div>

        {heard && (
          <p key={heard} className="fade-up mt-2.5 rounded-[18px] bg-contrast/[0.07] px-4 py-3 text-[15px] font-medium leading-snug">{heard}</p>
        )}
        {draft && (
          <div className="mt-3.5">
            <EmailCard key={draft.subject + draft.body} draft={draft} onClose={() => setDraft(null)} />
          </div>
        )}
        {reply ? (
          <p className="fade-up mt-3.5 max-h-[340px] overflow-y-auto whitespace-pre-wrap px-4 text-[15px] leading-relaxed" style={{ animationDelay: '80ms' }}>
            {reply}
          </p>
        ) : (
          (heard || closingApps) &&
          state === 'thinking' && (
            <p className="mt-3.5 flex items-center gap-2.5 px-3 text-[15px] leading-relaxed text-muted">
              <ThinkingOrb state="composing" size={20} theme="dark" aria-hidden /> Thinking…
            </p>
          )
        )}
        {report && (
          <div className="mt-3.5 px-4">
            <Checks report={report} columns={2} only={report.apps.some((a) => a.now) ? 'memory' : undefined} />
            {report.apps.length > 0 && (
              <div className="mt-3">
                <UnusedApps card report={report} acts={{ close: (n) => apps('close', n), end: (n) => apps('end', [n]), keep: () => apps('keep'), busy: closingApps }} />
              </div>
            )}
          </div>
        )}
        {canReply && reply && (
          <p className={`mt-2 px-4 text-[13px] text-muted ${state === 'speaking' || state === 'listening' ? '' : 'invisible'}`}>Say “reply” and your answer</p>
        )}
        {confirm && <p className="mt-3 px-4 text-sm font-medium text-saffron">{confirm}</p>}

        <div className="mt-4">
          <Beam on={state === 'thinking'} size="md" theme="dark" colors="sunset" lively>
            <form
              className="relative flex h-[54px] items-center overflow-clip rounded-full border border-line bg-surface pl-5 pr-[5px] transition-colors has-[input:focus-visible]:border-contrast/30"
              onSubmit={(e) => {
                e.preventDefault()
                send()
              }}
            >
              <input
                ref={input}
                value={typed}
                onChange={(e) => setTyped(e.target.value)}
                onFocus={cancelHide}
                className="h-full min-w-0 flex-1 bg-transparent pr-3 text-[15px] text-fg outline-none"
                aria-label="Type a message"
              />
              {!typed && (
                <span className="pointer-events-none absolute inset-y-0 left-5 flex items-center gap-2 text-[15px] text-muted">
                  Type or hold
                  <kbd className="ov-key">Ctrl</kbd>
                  <kbd className="ov-key">Alt</kbd>
                  to speak
                </span>
              )}
              <Metal theme="dark" preset="gold">
                <button className="grid size-[42px] place-items-center rounded-full text-fg" aria-label="Send" title="Send">
                  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                    <path d="M12 19V5M5 12l7-7 7 7" />
                  </svg>
                </button>
              </Metal>
            </form>
          </Beam>
        </div>
      </div>
    </div>
  )
}
