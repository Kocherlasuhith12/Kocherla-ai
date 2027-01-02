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
import { click } from '../lib/sfx'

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

const EXAMPLE: Record<UiLang, string> = { en: '“Hey Kocherla, what time is it?”', te: '“హే కొచ్చెర్ల, టైమ్ ఎంత?”', hi: '“हे कोचेर्ला, अभी कितने बजे हैं?”' }

/** Talking by voice. Typing is on Home and older conversations on their own page; here is the last question and answer. */
export function Assistant({ title, talk, uiLang, status, theme }: { title: string; talk: Talk; uiLang: UiLang; status: Status | null; theme: Theme }) {
  const { client, state, view, awake, level, micOn, lines, notices, error, connLost, wake, setWake, language, setLanguage, speed, setSpeed } = talk
  const [voice, setVoice] = useState<VoiceState_ | null>(null)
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
    // follows an answer that is being written; links and a draft are read from the top
    if (!lines[lines.length - 1]?.links && !lines[lines.length - 1]?.email) scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: 'smooth' })
  }, [lines])

  // Push to talk with the Space bar (ignored while typing in an input).
  useEffect(() => {
    const isTyping = (e: KeyboardEvent) => (e.target as HTMLElement)?.closest('input:not([type=range]), textarea, select')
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
  const turn = lines.slice(Math.max(0, lines.map((l) => l.role).lastIndexOf('user')))
  const heard = turn[0]?.role === 'user' ? turn[0] : undefined
  const replies = turn.filter((l) => l.role === 'assistant')
  const latest = lines[lines.length - 1] // "Stopped", "Saved to memory", …
  // the ring makes room for what is below it
  const cards = replies.some((l) => l.links || l.email)
  const long = cards || replies.some((l) => l.text.length > 160)
  const ring = cards || (talk.pending && replies.length) ? 'tiny' : talk.pending || long ? 'small' : 'full'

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

  const resting = awake && micOn && state === 'listening' ? L('Say “take rest” when you don’t need me') : '' // how to end it
  const hint =
    resting ||
    (state === 'speaking'
      ? L('Talk or press Stop to interrupt')
      : micOn && state === 'listening'
        ? L('Go ahead, I’m listening')
        : micOn && wake
          ? L('Or hold Space to talk')
          : micOn
            ? L('Hold Space to talk')
            : L('Your voice stays on this device'))

  return (
    <>
      <div className="relative z-10 -my-[5px] flex min-h-11 shrink-0 items-center justify-between gap-3">
        <h1 className="page-title">{title}</h1>
        {lines.length > 0 && (
          <button className="btn-ghost shrink-0" onClick={talk.startOver}>
            <PlusIcon /> {L('New conversation')}
          </button>
        )}
      </div>
      {/* it begins behind the title, so that the ring's glow is not cut off there */}
      <section className="stage -mt-14 flex flex-auto shrink-0 flex-col overflow-x-hidden overflow-y-auto px-2 pt-6 max-wide:pt-14 wide:min-h-0 wide:flex-1 wide:shrink">
      {/* all of it stays in view; only the answer gives way, and scrolls */}
      <div className="flex min-h-0 max-w-full flex-1 flex-col items-center justify-center-safe gap-5 pb-4 pt-2 *:shrink-0">
        <Orb size={ring} state={view} theme={theme} level={level} outputLevel={() => client.current?.outputLevel() ?? 0} />

        <div className="relative -mt-2 text-center" aria-live="polite">
          <p className="indic font-display text-2xl font-light tracking-tight text-fg sm:text-[28px]">{label}</p>
          {(!turn.length || resting) && <p className="mt-1.5 text-sm text-subtle">{hint}</p>}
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

        <div className={`flex w-[44rem] max-w-full flex-col text-center ${long ? 'min-h-32 shrink!' : ''}`}>
          {heard && (
            <p lang={heard.lang} className="indic line-clamp-2 shrink-0 break-words text-[15px] text-muted" title={heard.text}>
              “{heard.text}”
            </p>
          )}
          {replies.length > 0 && (
            <div ref={scroller} className="mt-2 min-h-0 space-y-2 overflow-y-auto max-wide:max-h-[50vh]" aria-live="polite">
              {replies.map((l) => (
                <div key={l.id} lang={l.lang}>
                  {l.text && <p className="indic whitespace-pre-wrap break-words text-[19px] leading-relaxed text-fg">{l.text}</p>}
                  {l.links && (
                    <div className="mx-auto max-w-xl text-left">
                      <Links links={l.links} />
                    </div>
                  )}
                  {l.email && (
                    <div className="mx-auto mt-2 max-w-xl text-left">
                      <EmailCard draft={l.email} onClose={() => talk.closeEmail(l.id)} />
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
          {latest?.role === 'system' && (
            <p key={latest.id} className="indic fade-up mt-2 shrink-0 text-[13px] text-subtle" role="status">
              {latest.text}
            </p>
          )}
          {!turn.length && (
            <p className="indic text-sm text-muted">
              {L('Try saying')} <span lang={uiLang}>{EXAMPLE[uiLang]}</span>
            </p>
          )}
        </div>
        <ConfirmBox talk={talk} className="w-[28rem] max-w-full" />

        <Glass className="flex flex-wrap items-center justify-center gap-2 rounded-[30px] p-2.5">
          <button className="btn-ghost !gap-3 !p-0 !pr-5" onClick={() => { click(); void talk.toggleMic(false) }}>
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
          <label className="flex h-9 items-center gap-2.5 px-2 tabular-nums text-fg" title={L('Speech speed')}>
            {L('Speed')} {speed.toFixed(1)}×
            <input type="range" min={0.7} max={1.4} step={0.1} value={speed} onChange={(e) => setSpeed(+e.target.value)} className="w-20 accent-teal" aria-label={L('Speech speed')} />
          </label>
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
            {L('The speech recognition model is not installed. Open AI Models → Speech models to download it, or type on Home.')}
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
    </>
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
