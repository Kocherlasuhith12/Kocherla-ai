import { useEffect, useRef, useState } from 'react'
import { EmailCard } from '../components/EmailCard'
import { Glass } from '../components/Glass'
import { Beam } from '../components/Beam'
import { Metal } from '../components/Metal'
import { Orb } from '../components/Orb'
import { ConfirmBox, Links } from '../components/Reply'
import { Segmented } from '../components/Segmented'
import { api, type Status } from '../lib/api'
import type { Talk } from '../lib/assistant'
import type { Theme } from '../lib/daytime'
import { t, useT, type UiLang } from '../lib/i18n'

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

export function Assistant({ talk, uiLang, status, theme }: { talk: Talk; uiLang: UiLang; status: Status | null; theme: Theme }) {
  const { client, state, view, level, micOn, lines, notices, error, connLost, lastMetrics, wake, setWake, language, setLanguage, speed, setSpeed, model, setModel, models } = talk
  const [voice, setVoice] = useState<VoiceState_ | null>(null)
  const [typed, setTyped] = useState('')
  const scroller = useRef<HTMLDivElement>(null)
  const pttDown = useRef(false)
  const L = useT()

  useEffect(() => {
    api.get<VoiceState_>('/api/speech/voices').then(setVoice).catch(() => {})
  }, [])
  const chooseGender = async (g: Gender) => {
    if (voice?.gender === g) return
    try {
      setVoice(await api.put<VoiceState_>('/api/speech/gender', { gender: g }))
    } catch (e) {
      talk.setError(e instanceof Error ? e.message : String(e))
    }
  }
  // Languages whose voice for the chosen set is not installed (another installed voice is used).
  const voiceMissing = voice?.gender
    ? Object.entries(voice.profiles[voice.gender]?.installed ?? {})
        .filter(([, ok]) => !ok)
        .map(([lang]) => LANGS.find((l) => l.id === lang)?.label ?? lang)
    : []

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
  }, [client])

  const busy = state === 'thinking' || state === 'speaking'
  const sendTyped = () => {
    const text = typed.trim()
    if (!text) return
    setTyped('')
    void talk.ask(text)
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
    <div className="flex min-h-0 flex-1 flex-col gap-3 lg:flex-row">
      {/* Presence column */}
      <section className="stage flex min-h-0 shrink-0 flex-col overflow-x-hidden overflow-y-auto px-2 lg:flex-1 lg:shrink">
      <div className="m-auto flex max-w-full flex-col items-center gap-5 py-4">
        <Orb state={view} theme={theme} level={level} outputLevel={() => client.current?.outputLevel() ?? 0} />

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

        <Glass className="flex flex-wrap items-center justify-center gap-2 rounded-[30px] p-2.5">
          <button className="btn-ghost !gap-3 !p-0 !pr-5" onClick={() => void talk.toggleMic(false)}>
            <Metal theme={theme}>
              <span className="grid size-11 place-items-center rounded-full text-fg">
                <MicIcon />
              </span>
            </Metal>
            {micOn ? t('stop', uiLang) : t('start', uiLang)}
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
          <Beam on={busy} size="sm" theme={theme}>
            <button
              className="btn-ghost !px-5 !py-2.5"
              disabled={!busy}
              onClick={() => client.current?.interrupt()}
            >
              <StopIcon /> {L('Stop')}
            </button>
          </Beam>
        </Glass>

        <Glass className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 rounded-[24px] px-2 py-1.5 text-sm">
          <Segmented
            label={L('Conversation language')}
            value={language}
            options={LANGS.map((l) => ({ id: l.id as string, label: l.id === 'auto' ? L('Auto') : l.label }))}
            onChange={setLanguage}
          />
          <button
            role="switch"
            aria-checked={wake}
            onClick={() => setWake(!wake)}
            className="flex h-9 items-center gap-2.5 rounded-full text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal"
          >
            <span className="switch" />
            “Hey Kocherla”
          </button>
          {voice?.gender && (
            <Segmented label={L('Voice')} value={voice.gender} options={GENDERS.map((g) => ({ id: g.id, label: L(g.label) }))} onChange={(g) => void chooseGender(g)} />
          )}
        </Glass>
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
      </div>
      </section>

      {/* Conversation column */}
      <Glass as="section" className="flex h-[70vh] min-h-0 w-full shrink-0 flex-col rounded-[28px] lg:h-auto lg:w-[400px]" aria-label={L('Conversation')}>
        <div className="flex items-center gap-2 border-b border-line px-4 py-3">
          <select className="input !w-auto min-w-0 flex-1 !rounded-full !py-1.5" value={model} onChange={(e) => setModel(e.target.value)} aria-label={L('Model')}>
            {models.map((m) => (
              <option key={`${m.provider}/${m.id}`} value={`${m.provider}/${m.id}`}>
                {m.id} · {m.provider}
                {m.parameters ? ` · ${m.parameters}` : ''}
              </option>
            ))}
          </select>
          <label className="flex shrink-0 items-center gap-1.5 text-xs tabular-nums text-muted" title={L('Speech speed')}>
            {speed.toFixed(1)}×
            <input type="range" min={0.7} max={1.4} step={0.1} value={speed} onChange={(e) => setSpeed(+e.target.value)} className="w-16 accent-teal" />
          </label>
          <button
            className="btn-ghost shrink-0 !px-3 !py-1.5"
            title={L('New conversation')}
            onClick={talk.startOver}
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
                      : 'rounded-2xl rounded-bl-md border border-line bg-[var(--g-bubble)] px-3.5 py-2 text-fg'
                  }`}
                >
                  {l.text}
                  {l.links && <Links links={l.links} />}
                  {l.email && (
                    <div className="mt-2 w-[min(560px,70vw)] whitespace-normal">
                      <EmailCard draft={l.email} onClose={() => talk.closeEmail(l.id)} />
                    </div>
                  )}
                  {l.meta && <div className={`mt-1 text-[11px] ${l.role === 'user' ? 'opacity-60' : 'text-subtle'}`}>{l.meta}</div>}
                </div>
              </div>
            ),
          )}
        </div>

        <ConfirmBox talk={talk} className="m-3" />

        <form
          className="p-3"
          onSubmit={(e) => {
            e.preventDefault()
            sendTyped()
          }}
        >
          <Beam on={state === 'thinking'} size="line" theme={theme}>
            <div className="flex items-center gap-2 rounded-full border border-line bg-[var(--g-well)] py-1.5 pl-4 pr-1.5 shadow-[var(--g-well-shadow)] transition focus-within:border-contrast/25 focus-within:ring-4 focus-within:ring-contrast/[0.05]">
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
          </Beam>
        </form>
        {lastMetrics && (
          <p className="px-5 pb-3 text-[11px] text-subtle">
            {L('Last turn:')} {String(lastMetrics.provider ?? '')} {String(lastMetrics.model ?? '')}
            {lastMetrics.turn_s != null && ` · ${L('total {s} s', { s: String(lastMetrics.turn_s) })}`}
          </p>
        )}
      </Glass>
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
