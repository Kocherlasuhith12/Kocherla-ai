import { type CSSProperties, useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { playWakeChime, preloadWakeSound, wakeBands } from '../lib/chime'
import { api } from '../lib/api'
import { VoiceClient, type VoiceEvent, type VoiceState } from '../lib/voice'
import { EmailCard, type EmailDraft } from '../components/EmailCard'

// Load the user's own wake sound (if any) before the first "Hey Kocherla".
preloadWakeSound()

// The desktop overlay (#overlay), in its own transparent, always-on-top window at the top centre
// of the screen. The desktop app sizes that window to whatever this page shows:
//   hidden  - nothing (background listening off, nothing going on)
//   notch   - a small pill hanging from the top edge while it listens for "Hey Kocherla"
//             (it doubles as the "microphone is on" indicator)
//   open    - the card: what you said, the answer, and a box to type in
// It listens for the wake phrase only while "Listen for Hey Kocherla in the background" is on and
// the main KOCHERLA window is hidden or minimised. Holding Ctrl+Alt (watched by the desktop app)
// is push-to-talk at any time. In an ordinary browser tab it shows the card and never opens the mic.

type Invoke = (cmd: string, args?: Record<string, unknown>) => Promise<unknown>
const tauri = (window as unknown as { __TAURI_INTERNALS__?: { invoke: Invoke } }).__TAURI_INTERNALS__
const invoke: Invoke = (cmd, args) => (tauri ? tauri.invoke(cmd, args) : Promise.resolve(null))

const HIDE_AFTER_MS = 8000
const POLL_MS = 3000
const BARS = [0.55, 0.85, 1, 0.8, 0.6]

declare global {
  interface Window {
    __kocherlaPtt?: (down: boolean) => void
  }
}

/** The small orange, red and black orb. It always drifts and breathes; while KOCHERLA is
 * listening, thinking or speaking it swirls faster and glows brighter. */
function FireDot({ size = 18, busy = false, active = false }: { size?: number; busy?: boolean; active?: boolean }) {
  const fast = busy || active
  const blob = (bg: string, anim: string, secs: number): CSSProperties => ({
    position: 'absolute',
    inset: '-20%',
    borderRadius: '9999px',
    background: bg,
    filter: `blur(${Math.max(1, size / 7)}px)`,
    mixBlendMode: 'screen',
    animation: `${anim} ${fast ? secs / 2.5 : secs}s ease-in-out infinite`,
  })
  return (
    <span className="relative inline-grid shrink-0 place-items-center" style={{ width: size, height: size }}>
      {/* The aura outside the orb: a slowly turning ring of the same fire colours, and ripples
          that spread out while KOCHERLA is listening, thinking or speaking. */}
      <span
        aria-hidden
        className="pointer-events-none absolute rounded-full"
        style={{
          inset: -size * 0.7,
          background: 'conic-gradient(from 0deg, #ff7a1a00, #ff7a1a, #e11d2a, #ffb15c33, #ffd27a, #e11d2a, #ff7a1a00)',
          WebkitMask: 'radial-gradient(circle, transparent 40%, #000 47%, #000 60%, transparent 70%)',
          mask: 'radial-gradient(circle, transparent 40%, #000 47%, #000 60%, transparent 70%)',
          filter: `blur(${Math.max(1, size / 9)}px)`,
          opacity: fast ? 1 : 0.85,
          animation: `orb-spin ${fast ? 1.4 : 4.5}s linear infinite, aura-breathe ${fast ? 0.9 : 3.2}s ease-in-out infinite`,
          transition: 'opacity 400ms ease',
        }}
      />
      <span
        aria-hidden
        className="pointer-events-none absolute rounded-full"
        style={{
          inset: -size * 0.35,
          background: 'radial-gradient(circle, rgb(255 122 26 / 0.45) 0%, rgb(225 29 42 / 0.18) 45%, transparent 70%)',
          animation: `aura-breathe ${fast ? 0.9 : 3.2}s ease-in-out infinite`,
        }}
      />
      {fast &&
        [0, 0.6, 1.2].map((d) => (
          <span
            key={d}
            aria-hidden
            className="pointer-events-none absolute inset-0 rounded-full"
            style={{
              border: `${Math.max(1, size / 14)}px solid rgb(255 140 50 / 0.8)`,
              animation: `aura-ripple 1.8s cubic-bezier(0.2, 0.6, 0.3, 1) ${d}s infinite`,
            }}
          />
        ))}
    <span
      className="relative inline-block shrink-0 overflow-hidden rounded-full"
      style={{
        width: size,
        height: size,
        background: 'radial-gradient(circle at 50% 55%, #3a0606 0%, #120202 70%, #000 100%)',
        boxShadow: fast
          ? '0 0 16px rgb(255 122 26 / 0.85), 0 0 4px rgb(225 29 42 / 0.9)'
          : '0 0 10px rgb(255 122 26 / 0.5)',
        animation: `orb-breathe ${fast ? 0.9 : 3.2}s ease-in-out infinite`,
        transition: 'box-shadow 300ms ease',
      }}
    >
      <span style={{ position: 'absolute', inset: 0, animation: `orb-spin ${fast ? 1.6 : 6}s linear infinite` }}>
        <span style={blob('radial-gradient(circle at 35% 35%, #ffb15c 0%, #ff7a1a 35%, transparent 65%)', 'blob-a', 4)} />
        <span style={blob('radial-gradient(circle at 65% 60%, #e11d2a 0%, #b3121c 35%, transparent 65%)', 'blob-b', 5)} />
        <span style={blob('radial-gradient(circle at 50% 30%, #ffd27a 0%, transparent 45%)', 'blob-c', 3.4)} />
      </span>
      <span
        style={{
          position: 'absolute',
          inset: 0,
          borderRadius: '9999px',
          background: 'radial-gradient(circle at 32% 26%, rgb(255 255 255 / 0.35) 0%, transparent 28%)',
        }}
      />
    </span>
    </span>
  )
}

export function Overlay() {
  const [state, setState] = useState<VoiceState>('off')
  const [micOn, setMicOn] = useState(false)
  const [background, setBackground] = useState(false)
  const [open, setOpen] = useState(!tauri)
  const [heard, setHeard] = useState('')
  const [reply, setReply] = useState('')
  const [confirm, setConfirm] = useState<string | null>(null)
  const [typed, setTyped] = useState('')
  const [draft, setDraft] = useState<EmailDraft | null>(null)
  const draftRef = useRef(draft)
  const client = useRef<VoiceClient | null>(null)
  const openRef = useRef(open)
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const box = useRef<HTMLDivElement>(null)
  const input = useRef<HTMLInputElement>(null)
  const bars = useRef<(HTMLSpanElement | null)[]>([])
  const level = useRef(0)
  const live = useRef({ state })
  const ptt = useRef({ want: false, started: false })

  useEffect(() => {
    openRef.current = open
    draftRef.current = draft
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
    }
    if (!openRef.current) return done()
    setClosing(true)
    closeTimer.current = setTimeout(done, 280)
  }, [])

  const scheduleHide = useCallback(() => {
    cancelHide()
    hideTimer.current = setTimeout(() => {
      // keep it open while the user is typing in it, or has a draft to check
      if (document.activeElement === input.current && input.current?.value) return
      if (draftRef.current) return
      collapse()
    }, HIDE_AFTER_MS)
  }, [collapse])

  // The wake intro's animation: a light sweep and a burst, timed to the sound's length; the orb
  // and the bars follow the sound itself (wakeBands) in the frame loop.
  const [intro, setIntro] = useState<{ key: number; secs: number } | null>(null)
  const orbBox = useRef<HTMLSpanElement>(null)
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
          if (s === 'idle') {
            if (openRef.current) scheduleHide()
          } else if (s !== 'off') cancelHide()
          break
        }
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
          expand()
          break
        case 'transcript':
          setHeard(e.text as string)
          setReply('')
          setDraft(null)
          setConfirm(null)
          expand()
          break
        case 'assistant_delta':
          setReply((r) => r + (e.text as string))
          break
        case 'email_draft':
          setDraft({ to: e.to as string, name: e.name as string, subject: e.subject as string, body: e.body as string })
          expand()
          break
        case 'confirm_required':
          setConfirm(e.summary as string)
          break
        case 'tool': {
          const r = e.result as { status: string }
          if (r.status !== 'needs_confirmation') setConfirm(null)
          break
        }
        case 'connected':
          setState('idle')
          client.current?.configure({ wake_enabled: true, wake_sound: true })
          break
        case 'disconnected':
          setState('off')
          break
      }
    },
    [scheduleHide],
  )

  useEffect(() => {
    const c = new VoiceClient({ onEvent, onLevel: (v) => (level.current = v), onMicChange: setMicOn })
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
        await invoke('set_background', { on: cfg.background_wake })
        const want = cfg.background_wake && mainVisible === false
        if (want && !c.micOn) {
          await c.startMic()
          c.configure({ wake_enabled: true, wake_sound: true })
        } else if (!want && c.micOn && !openRef.current && !ptt.current.want) {
          c.stopMic()
        }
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

  // Voice bars in the pill: the mic while listening, the answer's voice while speaking.
  useEffect(() => {
    let raf = 0
    let smooth = 0
    const frame = (now: number) => {
      const bands = wakeBands(BARS.length)
      const orb = orbBox.current
      if (bands) {
        // The intro is playing: the bars are its spectrum, the orb swells and glows with it.
        const lvl = bands.reduce((a, b) => a + b, 0) / bands.length
        bands.forEach((v, i) => bars.current[i]?.style.setProperty('height', `${(4 + 14 * v).toFixed(1)}px`))
        if (orb) {
          orb.style.transform = `scale(${(1 + lvl * 0.45).toFixed(3)})`
          orb.style.filter = `brightness(${(1 + lvl * 0.9).toFixed(2)}) saturate(${(1 + lvl * 0.5).toFixed(2)})`
        }
        smooth = lvl
        raf = requestAnimationFrame(frame)
        return
      }
      if (orb && orb.style.transform) {
        orb.style.transform = ''
        orb.style.filter = ''
      }
      const s = live.current.state
      const raw =
        s === 'listening' || ptt.current.started
          ? Math.min(1, level.current * 7)
          : s === 'speaking'
            ? Math.min(1, (client.current?.outputLevel() ?? 0) * 6)
            : s === 'thinking'
              ? 0.35 + 0.25 * Math.sin(now / 160)
              : 0
      smooth += (raw - smooth) * 0.25
      BARS.forEach((k, i) => {
        const wobble = 0.5 + 0.5 * Math.sin(now / 140 + i * 1.3)
        const h = 4 + 12 * k * Math.max(0.12, smooth * (0.6 + 0.4 * wobble))
        bars.current[i]?.style.setProperty('height', `${h.toFixed(1)}px`)
      })
      raf = requestAnimationFrame(frame)
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [])

  const mode: 'hidden' | 'notch' | 'open' = open ? 'open' : micOn && background ? 'notch' : 'hidden'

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

  const send = () => {
    const text = typed.trim()
    if (!text) return
    setTyped('')
    setHeard(text)
    setReply('')
    cancelHide()
    client.current?.sendText(text)
  }

  const busy = state === 'listening' || state === 'thinking' || state === 'speaking'

  if (mode !== 'open') {
    return (
      <div ref={box} className="inline-block">
        {mode === 'notch' && (
          <button
            onClick={() => {
              expand()
              setTimeout(() => input.current?.focus(), 50)
            }}
            title="KOCHERLA is listening for “Hey Kocherla”"
            className="ov-pill flex h-[38px] w-[200px] items-center justify-center gap-3 rounded-b-2xl border border-t-0 border-line bg-canvas transition-transform duration-200 ease-out hover:scale-[1.04] active:scale-95"
          >
            <span ref={orbBox} className="inline-grid transition-transform duration-150">
              <FireDot size={14} active={!!intro || state === 'listening' || state === 'speaking'} />
            </span>
            <span className="flex h-4 items-center gap-[3px]">
              {BARS.map((_, i) => (
                <span key={i} ref={(el) => { bars.current[i] = el }} className="w-[3px] rounded-full bg-saffron" style={{ height: 4 }} />
              ))}
            </span>
          </button>
        )}
      </div>
    )
  }

  return (
    <div ref={box} className="inline-block">
      <div className={`${closing ? 'ov-close' : 'ov-open'} ov-card relative w-[600px] origin-top overflow-hidden rounded-b-[28px] border border-t-0 border-line bg-canvas px-5 pb-5 pt-5 text-fg shadow-2xl`}>
        {intro && (
          <>
            {/* a band of fire light sweeping across the card, and a glow rising from the top edge */}
            <span key={`s${intro.key}`} aria-hidden className="ov-sweep" style={{ animationDuration: `${intro.secs}s` }} />
            <span key={`g${intro.key}`} aria-hidden className="ov-glow" style={{ animationDuration: `${intro.secs}s` }} />
          </>
        )}
        <div className="flex items-center justify-between">
          <button onClick={openApp} title="Open KOCHERLA" className="grid size-8 place-items-center rounded-full transition-transform duration-200 hover:scale-110 active:scale-90">
            <span ref={orbBox} className="relative inline-grid transition-transform duration-150">
              {intro && <span key={intro.key} aria-hidden className="ov-burst" style={{ animationDuration: `${intro.secs}s` }} />}
              <FireDot size={20} busy={state === 'thinking'} active={!!intro || state === 'listening' || state === 'speaking'} />
            </span>
          </button>
          <span className="flex h-4 items-center gap-[3px]">
            {BARS.map((_, i) => (
              <span key={i} ref={(el) => { bars.current[i] = el }} className="w-[3px] rounded-full bg-saffron" style={{ height: 4 }} />
            ))}
          </span>
          <button onClick={stop} title="Stop (Esc)" aria-label="Stop" className="grid size-8 place-items-center rounded-full transition-transform duration-200 hover:bg-contrast/10 active:scale-90">
            <span className="size-3 rounded-[3px] bg-fg/80" />
          </button>
        </div>

        {heard && (
          <p key={heard} className="fade-up mt-3 rounded-2xl bg-contrast/[0.07] px-4 py-3 text-[15px] font-medium leading-snug">{heard}</p>
        )}
        {draft && (
          <div className="mt-4">
            <EmailCard key={draft.subject + draft.body} draft={draft} onClose={() => setDraft(null)} />
          </div>
        )}
        {(reply || (busy && heard)) && (
          <p className="fade-up mt-4 max-h-[340px] overflow-y-auto whitespace-pre-wrap px-1 text-[15px] leading-relaxed" style={{ animationDelay: '80ms' }}>
            {reply || <span className="text-muted">…</span>}
          </p>
        )}
        {confirm && <p className="mt-3 px-1 text-sm font-medium text-saffron">{confirm}</p>}

        <form
          className="relative mt-4"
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
            className="w-full bg-transparent px-1 py-1 text-[15px] text-fg outline-none"
            aria-label="Type a message"
          />
          {!typed && (
            <span className="pointer-events-none absolute inset-y-0 left-1 flex items-center gap-1.5 text-[15px] text-muted">
              Type or hold
              <kbd className="rounded-md bg-contrast/10 px-1.5 py-0.5 text-[11px] font-medium text-fg/80">ctrl</kbd>
              <kbd className="rounded-md bg-contrast/10 px-1.5 py-0.5 text-[11px] font-medium text-fg/80">alt</kbd>
              to speak
            </span>
          )}
        </form>
      </div>
    </div>
  )
}
