import { useCallback, useEffect, useRef, useState } from 'react'
import { Orb } from '../components/Orb'
import { api, type ModelInfo, type Status } from '../lib/api'
import { t, type UiLang } from '../lib/i18n'
import { VoiceClient, type VoiceEvent, type VoiceState } from '../lib/voice'

interface Line {
  id: number
  role: 'user' | 'assistant' | 'system'
  text: string
  lang?: string
  meta?: string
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
  const [typed, setTyped] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [connLost, setConnLost] = useState(false)
  const [connTick, setConnTick] = useState(0)
  const [lastMetrics, setLastMetrics] = useState<Record<string, unknown> | null>(null)
  const client = useRef<VoiceClient | null>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const pttDown = useRef(false)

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
          return [...ls.slice(0, -1), { ...last, meta: meta || 'done' }]
        })
        break
      }
      case 'wake':
        push({ role: 'system', text: `Wake phrase detected (“${e.heard}”)` })
        break
      case 'confirm_required':
        setPending({ action_id: e.action_id as string, summary: e.summary as string, risk: e.risk as string })
        break
      case 'tool': {
        const r = e.result as { status: string }
        if (r.status !== 'needs_confirmation') setPending(null)
        break
      }
      case 'memory_saved':
        push({ role: 'system', text: `Saved to memory: ${(e.memory as { text: string }).text}` })
        break
      case 'notice':
        setNotices((n) => [...n.slice(-4), e.message as string])
        break
      case 'interrupted':
        push({ role: 'system', text: e.reason === 'barge_in' ? 'Interrupted by your voice' : 'Stopped' })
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
    return () => c.close()
  }, [onEvent])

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

  return (
    <div className="flex h-full min-h-0 flex-col lg:flex-row">
      {/* Presence column */}
      <section className="flex flex-1 flex-col items-center justify-center gap-6 px-6 py-8">
        <Orb state={visualState} level={level} />
        <div className="text-center" aria-live="polite">
          <p className="indic text-xl font-medium tracking-tight sm:text-2xl">{label}</p>
          {micOn && (
            <p className="mt-2 inline-flex items-center gap-2 text-xs text-kumkum">
              <span className="relative flex size-2">
                <span className="absolute inline-flex size-full animate-ping rounded-full bg-kumkum opacity-75" />
                <span className="relative inline-flex size-2 rounded-full bg-kumkum" />
              </span>
              {t('mic_on', uiLang)} · audio stays on this device
            </p>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-center gap-3">
          <button className={micOn ? 'btn-ghost' : 'btn-primary'} onClick={toggleMic}>
            <MicIcon /> {micOn ? t('stop', uiLang) : t('start', uiLang)}
          </button>
          <button
            className="btn-ghost"
            disabled={!micOn}
            onPointerDown={() => client.current?.pttStart()}
            onPointerUp={() => client.current?.pttEnd()}
            onPointerLeave={() => client.current?.pttEnd()}
            title="Hold to talk (or hold Space)"
          >
            Hold to talk
          </button>
          <button className="btn-ghost" disabled={state !== 'thinking' && state !== 'speaking'} onClick={() => client.current?.interrupt()}>
            Stop
          </button>
        </div>

        <div className="flex flex-wrap items-center justify-center gap-2 text-sm">
          <div className="flex rounded-xl border border-white/10 p-0.5" role="radiogroup" aria-label="Conversation language">
            {LANGS.map((l) => (
              <button
                key={l.id}
                role="radio"
                aria-checked={language === l.id}
                onClick={() => setLanguage(l.id)}
                className={`rounded-lg px-3 py-1 transition ${language === l.id ? 'bg-white/10 text-white' : 'text-slate-400 hover:text-slate-200'}`}
              >
                {l.label}
              </button>
            ))}
          </div>
          <label className="flex items-center gap-2 rounded-xl border border-white/10 px-3 py-1.5 text-slate-300">
            <input type="checkbox" checked={wake} onChange={(e) => setWake(e.target.checked)} className="accent-teal" />
            “Hey Kocherla”
          </label>
        </div>

        {speechMissing && (
          <p className="max-w-md text-center text-sm text-saffron">
            The speech recognition model is not installed. Open <b>AI Models → Speech</b> to download it, or type below.
          </p>
        )}
        {connLost && (
          <p role="status" className="inline-flex items-center gap-2 text-sm text-saffron">
            <span className="size-2 animate-pulse rounded-full bg-saffron" />
            Reconnecting to the local KOCHERLA service…
          </p>
        )}
        {error && (
          <p role="alert" className="max-w-md text-center text-sm text-kumkum">
            {error}
          </p>
        )}
        {notices.map((n, i) => (
          <p key={i} className="max-w-md text-center text-xs text-slate-400">
            {n}
          </p>
        ))}
      </section>

      {/* Conversation column */}
      <section className="flex min-h-0 w-full flex-col border-t border-white/5 lg:w-[440px] lg:border-l lg:border-t-0">
        <div className="flex items-center gap-2 border-b border-white/5 p-3">
          <select className="input !w-auto flex-1" value={model} onChange={(e) => setModel(e.target.value)} aria-label="Model">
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
          <label className="flex items-center gap-1 text-xs text-slate-400" title="Speech speed">
            {speed.toFixed(1)}×
            <input type="range" min={0.7} max={1.4} step={0.1} value={speed} onChange={(e) => setSpeed(+e.target.value)} className="w-16 accent-saffron" />
          </label>
          <button
            className="btn-ghost !px-2.5"
            title="New conversation"
            onClick={() => {
              client.current?.send({ type: 'new_conversation' })
              setLines([])
            }}
          >
            New
          </button>
        </div>

        <div ref={scroller} className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
          {lines.length === 0 && (
            <div className="mt-10 space-y-2 text-center text-sm text-slate-500">
              <p>Try saying:</p>
              <p className="indic">“Hey Kocherla, what time is it?”</p>
              <p className="indic">“హే కొచ్చెర్ల, కృత్రిమ మేధస్సు అంటే ఏమిటి?”</p>
              <p className="indic">“हे कोचेर्ला, मुझे एक कहानी सुनाओ”</p>
            </div>
          )}
          {lines.map((l) =>
            l.role === 'system' ? (
              <p key={l.id} className="text-center text-xs text-slate-500">
                {l.text}
              </p>
            ) : (
              <div key={l.id} className={`flex ${l.role === 'user' ? 'justify-end' : 'justify-start'}`}>
                <div
                  lang={l.lang}
                  className={`indic max-w-[85%] whitespace-pre-wrap rounded-2xl px-3.5 py-2 text-[15px] ${
                    l.role === 'user' ? 'bg-teal/15 text-teal-50' : 'bg-white/[0.05] text-slate-100'
                  }`}
                >
                  {l.text}
                  {l.meta && <div className="mt-1 text-[11px] text-slate-500">{l.meta}</div>}
                </div>
              </div>
            ),
          )}
        </div>

        {pending && (
          <div className="m-3 rounded-xl border border-saffron/40 bg-saffron/10 p-3 text-sm" role="alertdialog" aria-label="Confirm action">
            <p className="font-medium text-saffron">Confirmation needed ({pending.risk})</p>
            <p className="mt-1 text-slate-200">{pending.summary}</p>
            <div className="mt-2 flex gap-2">
              <button className="btn-primary" onClick={() => client.current?.send({ type: 'confirm', action_id: pending.action_id, approve: true })}>
                Allow
              </button>
              <button
                className="btn-ghost"
                onClick={() => {
                  client.current?.send({ type: 'confirm', action_id: pending.action_id, approve: false })
                  setPending(null)
                }}
              >
                Deny
              </button>
            </div>
          </div>
        )}

        <form
          className="flex gap-2 border-t border-white/5 p-3"
          onSubmit={(e) => {
            e.preventDefault()
            void sendTyped()
          }}
        >
          <input className="input" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={t('type_here', uiLang)} aria-label="Message" />
          <button className="btn-primary" type="submit" disabled={!typed.trim()}>
            Send
          </button>
        </form>
        {lastMetrics && (
          <p className="px-3 pb-2 text-[11px] text-slate-500">
            Last turn: {String(lastMetrics.provider ?? '')} {String(lastMetrics.model ?? '')}
            {lastMetrics.turn_s != null && ` · total ${lastMetrics.turn_s}s`}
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
