import { EmailCard, type EmailDraft } from '../components/EmailCard'
import { playWakeChime, preloadWakeSound } from '../lib/chime'
import { useCallback, useEffect, useRef, useState } from 'react'
import { Orb } from '../components/Orb'
import { api, type ModelInfo, type Status } from '../lib/api'
import { t, useT, type UiLang } from '../lib/i18n'
import { VoiceClient, type VoiceEvent, type VoiceState } from '../lib/voice'

// Load the user's own wake sound (if any) before the first "Hey Kocherla".
preloadWakeSound()

interface Line {
  id: number
  role: 'user' | 'assistant' | 'system'
  text: string
  lang?: string
  meta?: string
  links?: Link[]
  email?: EmailDraft // a draft KOCHERLA wrote; shown as an editable card
}

interface Link {
  title: string
  source: string
  url: string
}

/** Headlines / search results of an action, shown as links under the reply (https only). */
function linksOf(r: { status: string; tool?: string; result?: Record<string, unknown> }): Link[] | null {
  if (r.status !== 'ok' || !r.result) return null
  const raw = (r.tool === 'news' ? r.result.items : r.tool === 'web_search' ? r.result.results : null) as
    | { title: string; source: string; url: string }[]
    | null
  const links = (raw ?? []).filter((x) => /^https:\/\//.test(x.url)).map(({ title, source, url }) => ({ title, source, url }))
  return links.length ? links.slice(0, 5) : null
}

interface Pending {
  action_id: string
  summary: string
  risk: string
}

const LANGS = [
  { id: 'auto', label: 'Auto' },
  { id: 'en', label: 'English' },
  { id: 'te', label: 'తెలుగు' },
  { id: 'hi', label: 'हिन्दी' },
]

type Gender = 'male' | 'female'

interface VoiceState_ {
  gender: Gender | null
  profiles: Record<Gender, { installed: Record<string, boolean> }>
}

const GENDERS: { id: Gender; label: string }[] = [
  { id: 'male', label: 'Male' },
  { id: 'female', label: 'Female' },
]

let lineId = 0

export function Assistant({ uiLang, status, onStatusChange }: { uiLang: UiLang; status: Status | null; onStatusChange: () => void }) {
  const [state, setState] = useState<VoiceState>('off')
  const [level, setLevel] = useState(0)
  const [micOn, setMicOn] = useState(false)
  const [lines, setLines] = useState<Line[]>([])
  const [notices, setNotices] = useState<string[]>([])
  const [pending, setPending] = useState<Pending | null>(null)
  const [wake, setWake] = useState(true)
  const [language, setLanguage] = useState('auto')
  const [models, setModels] = useState<ModelInfo[]>([])
  const [model, setModel] = useState<string>('')
  const [speed, setSpeed] = useState(1)
  const [voice, setVoice] = useState<VoiceState_ | null>(null)
  const [typed, setTyped] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [connLost, setConnLost] = useState(false)
  const [connTick, setConnTick] = useState(0)
  const [lastMetrics, setLastMetrics] = useState<Record<string, unknown> | null>(null)
  const client = useRef<VoiceClient | null>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const pttDown = useRef(false)
  const pendingLinks = useRef<Link[] | null>(null)
  const L = useT()
  const Lr = useRef(L) // the voice event handler is created once; it reads the current language here
  useEffect(() => {
    Lr.current = L
  }, [L])

  const push = (l: Omit<Line, 'id'>) => setLines((ls) => [...ls.slice(-60), { ...l, id: ++lineId }])
  const appendAssistant = (delta: string) =>
    setLines((ls) => {
      const last = ls[ls.length - 1]
      if (last?.role === 'assistant' && !last.meta) return [...ls.slice(0, -1), { ...last, text: last.text + delta }]
      return [...ls, { id: ++lineId, role: 'assistant', text: delta }]
    })

  const onEvent = useCallback((e: VoiceEvent) => {
    switch (e.type) {
      case 'state':
        setState(e.state as VoiceState)
        break
      case 'transcript':
        push({ role: 'user', text: e.text as string, lang: e.response_language as string })
        break
      case 'assistant_delta':
        appendAssistant(e.text as string)
        break
      case 'assistant_done': {
        const m = (e.metrics ?? {}) as Record<string, unknown>
        setLastMetrics(m)
        // read the ref here, not in the updater: React may run an updater twice
        const links = pendingLinks.current ?? undefined
        pendingLinks.current = null
        setLines((ls) => {
          const last = ls[ls.length - 1]
          if (last?.role !== 'assistant') return ls
          const meta = [
            m.stt_s != null && `STT ${m.stt_s}s`,
            m.llm_ttft_s != null && `LLM first token ${m.llm_ttft_s}s`,
            m.tokens_per_s != null && `${m.tokens_per_s} tok/s`,
            m.first_audio_s != null && `first audio ${m.first_audio_s}s`,
          ]
            .filter(Boolean)
            .join(' · ')
          return [...ls.slice(0, -1), { ...last, meta: meta || 'done', links }]
        })
        break
      }
      case 'wake': {
        const secs = playWakeChime()
        client.current?.holdPlayback(secs)
        if (e.ack === 'sound') setTimeout(() => client.current?.soundDone(), secs * 1000)
        push({ role: 'system', text: Lr.current('Wake phrase detected (“{heard}”)', { heard: String(e.heard) }) })
        break
      }
      case 'greeting':
        push({ role: 'assistant', text: String(e.text) })
        break
      case 'email_draft':
        // the spoken reply that follows is appended to this line, above the card
        push({ role: 'assistant', text: '', email: { to: e.to as string, name: e.name as string, subject: e.subject as string, body: e.body as string } })
        break
      case 'confirm_required':
        setPending({ action_id: e.action_id as string, summary: e.summary as string, risk: e.risk as string })
        break
      case 'tool': {
        const r = e.result as { status: string; tool?: string; result?: Record<string, unknown> }
        if (r.status !== 'needs_confirmation') setPending(null)
        pendingLinks.current = linksOf(r)
        break
      }
      case 'memory_saved':
        push({ role: 'system', text: Lr.current('Saved to memory: {text}', { text: (e.memory as { text: string }).text }) })
        break
      case 'notice':
        setNotices((n) => [...n.slice(-4), e.message as string])
        break
      case 'interrupted':
        push({ role: 'system', text: e.reason === 'barge_in' ? Lr.current('Interrupted by your voice') : Lr.current('Stopped') })
        break
      case 'error':
        setError(`${e.where}: ${e.message}`)
        break
      case 'disconnected':
        setState('off')
        setConnLost(true)
        setPending(null)
        break
      case 'connected':
        setConnLost(false)
        setState('idle')
        setConnTick((n) => n + 1) // re-send settings to the new server session
        break
    }
  }, [])

  useEffect(() => {
    const c = new VoiceClient({ onEvent, onLevel: setLevel, onMicChange: setMicOn })
    client.current = c
    c.connect().catch(() => setConnLost(true)) // it keeps retrying by itself
    api.get<ModelInfo[]>('/api/models').then((ms) => setModels(ms.filter((m) => !m.id.includes('embed')))).catch(() => {})
    api.get<VoiceState_>('/api/speech/voices').then(setVoice).catch(() => {})
    return () => c.close()
  }, [onEvent])

  const chooseGender = async (g: Gender) => {
    if (voice?.gender === g) return
    try {
      setVoice(await api.put<VoiceState_>('/api/speech/gender', { gender: g }))
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }
  // Languages whose voice for the chosen set is not installed (another installed voice is used).
  const voiceMissing = voice?.gender
    ? Object.entries(voice.profiles[voice.gender]?.installed ?? {})
        .filter(([, ok]) => !ok)
        .map(([lang]) => LANGS.find((l) => l.id === lang)?.label ?? lang)
    : []

  useEffect(() => {
    if (!status) return
    const excluded = status.voice_excluded_models?.includes(model.split('/').slice(1).join('/'))
    if (!model || excluded) setModel(`${status.default_provider}/${status.default_model}`)
  }, [status, model])

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' })
  }, [lines])

  // Push to talk with the Space bar (ignored while typing in an input).
  useEffect(() => {
    const isTyping = (e: KeyboardEvent) => (e.target as HTMLElement)?.closest('input, textarea, select')
    const down = (e: KeyboardEvent) => {
      if (e.code !== 'Space' || e.repeat || isTyping(e) || !client.current?.micOn) return
      e.preventDefault()
      pttDown.current = true
      client.current.pttStart()
    }
    const up = (e: KeyboardEvent) => {
      if (e.code !== 'Space' || !pttDown.current) return
      pttDown.current = false
      client.current?.pttEnd()
    }
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    return () => {
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
    }
  }, [])

  const pushConfig = (extra: Record<string, unknown> = {}) => {
    const [provider, ...rest] = model.split('/')
    client.current?.configure({
      wake_enabled: wake,
      wake_sound: true, // the page plays the wake intro (or chirp) in place of a spoken acknowledgement
      language,
      speed,
      provider: provider || 'auto',
      model: rest.join('/') || null,
      ...extra,
    })
  }

  useEffect(() => {
    if (client.current?.connected) pushConfig()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wake, language, speed, model, connTick])

  const toggleMic = async () => {
    setError(null)
    const c = client.current!
    if (c.micOn) {
      c.interrupt()
      c.stopMic()
      return
    }
    try {
      await c.startMic()
      pushConfig()
      onStatusChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  const sendTyped = async () => {
    const text = typed.trim()
    if (!text) return
    setTyped('')
    setError(null)
    try {
      await client.current!.connect()
      pushConfig()
      client.current!.sendText(text)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  const label =
    !micOn && state !== 'thinking' && state !== 'speaking'
      ? t('off', uiLang)
      : state === 'idle'
        ? wake
          ? t('idle_wake', uiLang)
          : t('idle_ptt', uiLang)
        : state === 'off'
          ? t('off', uiLang)
          : t(state, uiLang)

  const speechMissing = status && !status.speech.stt_installed
  const visualState: VoiceState = micOn || state === 'thinking' || state === 'speaking' ? state : 'off'


  const hint =
    state === 'speaking'
      ? L('Talk or press Stop to interrupt')
      : state === 'listening'
        ? L('Go ahead, I’m listening')
        : micOn && wake
          ? L('Or hold Space to talk')
          : micOn
            ? L('Hold Space to talk')
            : L('Your voice stays on this device')

  return (
    <div className="flex h-full min-h-0 flex-col lg:flex-row">
      {/* Presence column */}
      <section className="relative flex flex-1 flex-col items-center justify-center gap-7 overflow-hidden px-6 py-10">
        {/* Soft vignette so the ring sits in its own space */}
        <div
          className="pointer-events-none absolute inset-0"
          style={{ background: 'radial-gradient(60% 55% at 50% 42%, color-mix(in oklab, var(--k-contrast) 4%, transparent), transparent 70%)' }}
        />

        <Orb state={visualState} level={level} outputLevel={() => client.current?.outputLevel() ?? 0} />

        <div className="relative -mt-2 text-center" aria-live="polite">
          <p className="indic font-display text-2xl font-light tracking-tight text-fg sm:text-[28px]">{label}</p>
          <p className="mt-1.5 text-sm text-subtle">{hint}</p>
          {micOn && (
            <p className="mt-3 inline-flex items-center gap-2 rounded-full border border-kumkum/25 bg-kumkum/[0.07] px-3 py-1 text-xs text-kumkum">
              <span className="relative flex size-1.5">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-kumkum opacity-75" />
                <span className="relative inline-flex size-1.5 rounded-full bg-kumkum" />
              </span>
              {t('mic_on', uiLang)} · {L('audio stays on this device')}
            </p>
          )}
        </div>

        <div className="relative flex flex-wrap items-center justify-center gap-2.5">
          <button className={`${micOn ? 'btn-ghost' : 'btn-primary'} !px-5 !py-2.5`} onClick={toggleMic}>
            <MicIcon /> {micOn ? t('stop', uiLang) : t('start', uiLang)}
          </button>
          <button
            className="btn-ghost !px-5 !py-2.5"
            disabled={!micOn}
            onPointerDown={() => client.current?.pttStart()}
            onPointerUp={() => client.current?.pttEnd()}
            onPointerLeave={() => client.current?.pttEnd()}
            title={L('Hold to talk (or hold Space)')}
          >
            {L('Hold to talk')}
          </button>
          <button
            className="btn-ghost !px-5 !py-2.5"
            disabled={state !== 'thinking' && state !== 'speaking'}
            onClick={() => client.current?.interrupt()}
          >
            <StopIcon /> {L('Stop')}
          </button>
        </div>

        <div className="relative flex flex-wrap items-center justify-center gap-2.5 text-sm">
          <div className="flex rounded-full border border-line bg-contrast/[0.03] p-1" role="radiogroup" aria-label={L('Conversation language')}>
            {LANGS.map((l) => (
              <button
                key={l.id}
                role="radio"
                aria-checked={language === l.id}
                onClick={() => setLanguage(l.id)}
                className={`rounded-full px-3.5 py-1 transition ${
                  language === l.id ? 'bg-surface text-fg shadow-sm ring-1 ring-line' : 'text-muted hover:text-fg'
                }`}
              >
                {l.id === 'auto' ? L('Auto') : l.label}
              </button>
            ))}
          </div>
          <button
            role="switch"
            aria-checked={wake}
            onClick={() => setWake(!wake)}
            className="flex items-center gap-2.5 rounded-full border border-line bg-contrast/[0.03] py-1 pl-1.5 pr-3.5 text-muted transition hover:text-fg"
          >
            <span className={`relative h-5 w-9 rounded-full transition ${wake ? 'bg-teal' : 'bg-contrast/15'}`}>
              <span className={`absolute top-0.5 size-4 rounded-full bg-white shadow transition-all ${wake ? 'left-[18px]' : 'left-0.5'}`} />
            </span>
            “Hey Kocherla”
          </button>
          {voice?.gender && (
            <div className="flex rounded-full border border-line bg-contrast/[0.03] p-1" role="radiogroup" aria-label={L('Voice')}>
              {GENDERS.map((g) => (
                <button
                  key={g.id}
                  role="radio"
                  aria-checked={voice.gender === g.id}
                  onClick={() => void chooseGender(g.id)}
                  className={`rounded-full px-3.5 py-1 transition ${
                    voice.gender === g.id ? 'bg-surface text-fg shadow-sm ring-1 ring-line' : 'text-muted hover:text-fg'
                  }`}
                >
                  {L(g.label)}
                </button>
              ))}
            </div>
          )}
        </div>
        {voiceMissing.length > 0 && (
          <p className="relative max-w-md text-center text-xs text-muted">
            {L('This voice is not installed for {langs}. Download it in AI Models; another voice is used until then.', {
              langs: voiceMissing.join(', '),
            })}
          </p>
        )}

        {speechMissing && (
          <p className="relative max-w-md text-center text-sm text-saffron">
            {L('The speech recognition model is not installed. Open AI Models → Speech models to download it, or type below.')}
          </p>
        )}
        {connLost && (
          <p role="status" className="relative inline-flex items-center gap-2 text-sm text-saffron">
            <span className="size-2 animate-pulse rounded-full bg-saffron" />
            {L('Reconnecting to the local KOCHERLA service…')}
          </p>
        )}
        {error && (
          <p role="alert" className="relative max-w-md text-center text-sm text-kumkum">
            {error}
          </p>
        )}
        {notices.map((n, i) => (
          <p key={i} className="relative max-w-md text-center text-xs text-muted">
            {n}
          </p>
        ))}
      </section>

      {/* Conversation column */}
      <section className="flex min-h-0 w-full flex-col border-t border-line bg-surface/60 lg:w-[440px] lg:border-l lg:border-t-0">
        <div className="flex items-center gap-2 border-b border-line px-4 py-3">
          <select className="input !w-auto flex-1 !rounded-full !py-1.5" value={model} onChange={(e) => setModel(e.target.value)} aria-label={L('Model')}>
            {models
              // Models that read their reasoning aloud are not offered for voice.
              .filter((m) => !status?.voice_excluded_models?.includes(m.id))
              .map((m) => (
                <option key={`${m.provider}/${m.id}`} value={`${m.provider}/${m.id}`}>
                  {m.id} · {m.provider}
                  {m.parameters ? ` · ${m.parameters}` : ''}
                </option>
              ))}
          </select>
          <label className="flex items-center gap-1.5 text-xs tabular-nums text-muted" title={L('Speech speed')}>
            {speed.toFixed(1)}×
            <input type="range" min={0.7} max={1.4} step={0.1} value={speed} onChange={(e) => setSpeed(+e.target.value)} className="w-16 accent-teal" />
          </label>
          <button
            className="btn-ghost !px-3 !py-1.5"
            title={L('New conversation')}
            onClick={() => {
              client.current?.send({ type: 'new_conversation' })
              setLines([])
            }}
          >
            <PlusIcon /> {L('New')}
          </button>
        </div>

        <div ref={scroller} className="min-h-0 flex-1 space-y-4 overflow-y-auto px-4 py-5">
          {lines.length === 0 && (
            <div className="mt-8 space-y-3 text-center">
              <p className="label">{L('Try saying')}</p>
              {['“Hey Kocherla, what time is it?”', '“హే కొచ్చెర్ల, కృత్రిమ మేధస్సు అంటే ఏమిటి?”', '“हे कोचेर्ला, मुझे एक कहानी सुनाओ”'].map((s) => (
                <p key={s} className="indic mx-auto w-fit rounded-full border border-line bg-contrast/[0.02] px-4 py-1.5 text-sm text-muted">
                  {s}
                </p>
              ))}
            </div>
          )}
          {lines.map((l) =>
            l.role === 'system' ? (
              <p key={l.id} className="fade-up text-center text-[11px] text-subtle">
                {l.text}
              </p>
            ) : (
              <div key={l.id} className={`fade-up flex ${l.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  lang={l.lang}
                  className={`indic max-w-[85%] whitespace-pre-wrap text-[15px] ${
                    l.role === 'user'
                      ? 'rounded-2xl rounded-br-md bg-fg px-3.5 py-2 text-canvas'
                      : 'rounded-2xl rounded-bl-md border border-line bg-contrast/[0.03] px-3.5 py-2 text-fg'
                  }`}
                >
                  {l.text}
                  {l.links && (
                    <ul className="mt-2 space-y-1 border-t border-line pt-2 text-[13px] whitespace-normal">
                      {l.links.map((k) => (
                        <li key={k.url} className="flex gap-1.5">
                          <span className="text-subtle">↗</span>
                          <a className="min-w-0 hover:underline" href={k.url} target="_blank" rel="noreferrer noopener">
                            <span className="line-clamp-1">{k.title}</span>
                            {k.source && <span className="text-[11px] text-subtle">{k.source}</span>}
                          </a>
                        </li>
                      ))}
                    </ul>
                  )}
                  {l.email && (
                    <div className="mt-2 w-[min(560px,70vw)] whitespace-normal">
                      <EmailCard
                        draft={l.email}
                        onClose={() => setLines((ls) => ls.map((x) => (x.id === l.id ? { ...x, email: undefined } : x)))}
                      />
                    </div>
                  )}
                  {l.meta && <div className={`mt-1 text-[11px] ${l.role === 'user' ? 'opacity-60' : 'text-subtle'}`}>{l.meta}</div>}
                </div>
              </div>
            ),
          )}
        </div>

        {pending && (
          <div className="fade-up m-3 rounded-2xl border border-saffron/35 bg-saffron/[0.07] p-4 text-sm" role="alertdialog" aria-label={L('Confirm action')}>
            <p className="font-medium text-saffron">{L('Confirmation needed ({risk})', { risk: L(pending.risk) })}</p>
            <p className="mt-1 text-fg">{pending.summary}</p>
            <div className="mt-3 flex gap-2">
              <button className="btn-primary" onClick={() => client.current?.send({ type: 'confirm', action_id: pending.action_id, approve: true })}>
                {L('Allow')}
              </button>
              <button
                className="btn-ghost"
                onClick={() => {
                  client.current?.send({ type: 'confirm', action_id: pending.action_id, approve: false })
                  setPending(null)
                }}
              >
                {L('Deny')}
              </button>
            </div>
          </div>
        )}

        <form
          className="p-3"
          onSubmit={(e) => {
            e.preventDefault()
            void sendTyped()
          }}
        >
          <div className="flex items-center gap-2 rounded-full border border-line bg-raised py-1.5 pl-4 pr-1.5 transition focus-within:border-contrast/25 focus-within:ring-4 focus-within:ring-contrast/[0.05]">
            <input
              className="min-w-0 flex-1 bg-transparent text-sm text-fg placeholder:text-subtle focus:outline-none"
              value={typed}
              onChange={(e) => setTyped(e.target.value)}
              placeholder={t('type_here', uiLang)}
              aria-label={L('Message')}
            />
            <button className="btn-primary !size-9 !p-0" type="submit" disabled={!typed.trim()} aria-label={L('Send')} title={L('Send')}>
              <SendIcon />
            </button>
          </div>
        </form>
        {lastMetrics && (
          <p className="px-5 pb-3 text-[11px] text-subtle">
            {L('Last turn:')} {String(lastMetrics.provider ?? '')} {String(lastMetrics.model ?? '')}
            {lastMetrics.turn_s != null && ` · ${L('total {s} s', { s: String(lastMetrics.turn_s) })}`}
          </p>
        )}
      </section>
    </div>
  )
}

function MicIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <rect x="9" y="3" width="6" height="11" rx="3" />
      <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
    </svg>
  )
}

function StopIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
      <rect x="5" y="5" width="14" height="14" rx="3" />
    </svg>
  )
}

function PlusIcon() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
      <path d="M12 5v14M5 12h14" />
    </svg>
  )
}

function SendIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M12 19V5M5 12l7-7 7 7" />
    </svg>
  )
}
