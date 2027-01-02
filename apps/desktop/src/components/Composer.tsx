import { useEffect, useRef, useState, type RefObject } from 'react'
import { ThinkingOrb } from 'thinking-orbs'
import { ApiError, MAX_FILE_MB, readFile } from '../lib/api'
import type { Line, Talk } from '../lib/assistant'
import type { Theme } from '../lib/daytime'
import { t, useLang, useT } from '../lib/i18n'
import { click } from '../lib/sfx'
import { Beam } from './Beam'
import { EmailCard } from './EmailCard'
import { Metal } from './Metal'
import { ConfirmBox, Links } from './Reply'

const EXAMPLES = ['Set an alarm for 6:30 am', 'Play Telugu songs', 'Remind me to call home at 7 pm', 'What’s the weather tomorrow?']

const FILES = '.pdf,.docx,.txt,.md,.csv,.json,.log,.html,.xml,text/*,image/*'
const FILE_PROBLEMS: Record<number, string> = {
  413: 'This file is too large. The limit is {mb} MB.',
  415: 'KOCHERLA cannot read this file. PDF, Word (.docx), text and picture files work.',
  422: 'There is no text in this file.',
  423: 'This PDF is locked with a password.',
}

let closedLine = 0 // the last line that was there when the answer was closed; kept when you go to another page

/** Ask by typing or by voice from Home. It is the same conversation as on the Voice Assistant page. */
export function Composer({ talk, theme, text, setText, input, openTalk }: { talk: Talk; theme: Theme; text: string; setText: (s: string) => void; input: RefObject<HTMLInputElement | null>; openTalk: () => void }) {
  const L = useT()
  const lang = useLang()
  const { micOn, view, models, notices, lines, file } = talk
  const [old, setOld] = useState(notices) // what was noticed before the latest question
  const [closed, setClosed] = useState(closedLine)
  const [reading, setReading] = useState(false)
  const [problem, setProblem] = useState('') // why the chosen file was not attached
  const picker = useRef<HTMLInputElement>(null)
  const mic = useRef<HTMLButtonElement>(null)

  const turn = lines.slice(Math.max(0, lines.map((l) => l.role).lastIndexOf('user'))).filter((l) => l.id > closed)
  const asked = turn[0]?.role === 'user' ? turn[0].text : ''
  const busy = view === 'thinking' || view === 'speaking'
  const hint =
    view === 'listening'
      ? L('Listening… speak in English, Telugu or Hindi')
      : busy
        ? t(view, lang)
        : micOn // it waits for the wake phrase: the microphone was turned on in the Voice Assistant
          ? t(talk.wake ? 'idle_wake' : 'idle_ptt', lang)
          : L('Ask KOCHERLA anything, in English, Telugu or Hindi')
  const micLabel = micOn ? L('Stop listening') : L('Start listening')
  const note = problem || (file?.cut ? L('Only the beginning of this file is used.') : notices === old ? '' : notices[notices.length - 1])

  const attach = async (f: File) => {
    setReading(true)
    setProblem('')
    try {
      talk.setFile(await readFile(f, lang))
      input.current?.focus()
    } catch (e) {
      const why = e instanceof ApiError ? FILE_PROBLEMS[e.status] : undefined
      setProblem(why ? L(why, { mb: MAX_FILE_MB }) : e instanceof Error ? e.message : String(e))
    } finally {
      setReading(false)
    }
  }
  const close = () => {
    if (busy) talk.client.current?.interrupt()
    talk.setError(null)
    closedLine = lines[lines.length - 1]?.id ?? 0
    setClosed(closedLine)
  }

  const tool = 'ring-focus inline-flex min-h-10 shrink-0 items-center rounded-[10px] text-[14px] font-medium transition-colors pointer-coarse:min-h-11'
  return (
    <div className="flex flex-col gap-3">
      <Answer talk={talk} theme={theme} turn={turn} close={close} openTalk={openTalk} />

      <div className="flex flex-wrap items-center gap-2">
        <div className="contents" role="group" aria-label={L('Examples')}>
          {EXAMPLES.map((x) => (
            <button
              key={x}
              type="button"
              className="ring-focus min-h-10 rounded-full border border-line bg-surface px-4 text-left text-[14px] normal-nums text-fg transition-colors hover:border-fg pointer-coarse:min-h-11"
              onClick={() => {
                setText(L(x))
                input.current?.focus()
              }}
            >
              {L(x)}
            </button>
          ))}
        </div>
        {asked && (
          <p className="ml-auto min-w-0 max-w-full truncate text-[14px] text-muted" title={asked}>
            {L('Asked:')} <span className="text-fg">“{asked}”</span>
          </p>
        )}
      </div>

      <Beam on={busy} size="md" theme={theme}>
        <form
          className="overflow-clip rounded-[22px] border border-line bg-surface shadow-[var(--k-float)] transition-colors has-[input[type=text]:focus-visible]:border-fg"
          onSubmit={(e) => {
            e.preventDefault()
            if (reading) return
            const question = text.trim() || (file ? L('What is in this file?') : '')
            if (!question) return input.current?.focus()
            setOld(notices)
            setProblem('')
            setText('')
            click()
            void talk.ask(question, file)
          }}
        >
          <input
            ref={input}
            type="text"
            className="block h-16 w-full bg-transparent px-[22px] text-[18px] normal-nums text-fg placeholder:text-hint focus:outline-none"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder={file && view === 'off' ? L('Ask about {name}', { name: file.name }) : hint}
            aria-label={L('Ask KOCHERLA')}
            maxLength={2000}
            autoComplete="off"
          />
          <div className="flex flex-wrap items-center gap-1.5 border-t border-line bg-side px-2.5 py-2">
            <input
              ref={picker}
              type="file"
              className="hidden"
              accept={FILES}
              onChange={(e) => {
                const f = e.target.files?.[0]
                e.target.value = '' // the same file can be chosen again
                if (f) void attach(f)
              }}
            />
            {file ? (
              <span className={`${tool} max-w-[min(18rem,100%)] border border-line bg-surface pl-3 text-fg`}>
                <span className="min-w-0 truncate" title={file.name}>
                  {file.name}
                </span>
                <button
                  type="button"
                  className="ring-focus grid size-10 shrink-0 place-items-center rounded-[10px] text-soft hover:text-fg pointer-coarse:size-11"
                  onClick={() => {
                    talk.setFile(null)
                    input.current?.focus()
                  }}
                  aria-label={L('Remove {name}', { name: file.name })}
                  title={L('Remove {name}', { name: file.name })}
                >
                  <Cross size={12} />
                </button>
              </span>
            ) : (
              <button type="button" className={`${tool} gap-2 px-3 text-soft hover:bg-hover hover:text-fg disabled:opacity-60`} disabled={reading} onClick={() => picker.current?.click()} title={L('PDF, Word, text or picture. KOCHERLA reads it on your PC.')}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
                  <path d="M12 5v14M5 12h14" />
                </svg>
                {reading ? L('Reading…') : L('Attach')}
              </button>
            )}
            <select
              className="ring-focus h-10 min-w-0 max-w-[45%] rounded-[10px] border border-line bg-surface px-2.5 text-[14px] font-medium normal-nums text-fg pointer-coarse:h-11"
              value={talk.model}
              onChange={(e) => talk.setModel(e.target.value)}
              aria-label={L('Model')}
            >
              {!models.some((m) => `${m.provider}/${m.id}` === talk.model) && <option value={talk.model}>{talk.model.split('/').slice(1).join('/') || '…'}</option>}
              {models.map((m) => (
                <option key={`${m.provider}/${m.id}`} value={`${m.provider}/${m.id}`}>
                  {models.filter((x) => x.id === m.id).length > 1 ? `${m.id} · ${m.provider}` : m.id}
                </option>
              ))}
            </select>
            <p className={`min-w-0 flex-1 px-2 text-right empty:absolute ${problem ? 'line-clamp-2 text-[14px] font-medium text-fg' : 'truncate text-[13px] text-muted'} ${note ? 'max-sm:order-last max-sm:basis-full max-sm:whitespace-normal max-sm:text-left' : ''}`} role="status" title={note}>
              {note}
            </p>
            <div className="ml-auto flex shrink-0 items-center gap-1.5">
              <button
                ref={mic}
                type="button"
                className={`ring-focus grid size-11 shrink-0 place-items-center rounded-full border transition-colors disabled:opacity-60 ${micOn ? 'border-fg bg-fg text-canvas' : 'border-line bg-surface text-fg hover:bg-hover'}`}
                disabled={reading}
                onClick={() => {
                  setOld(notices)
                  setProblem('')
                  click()
                  void talk.toggleMic(true)
                }}
                aria-label={micLabel}
                title={micLabel}
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                  <path d="M9 6a3 3 0 0 1 6 0v5a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3" />
                </svg>
              </button>
              <Metal theme={theme} reflect={mic} className="[zoom:calc(1/var(--fit))]">
                <button className="grid size-[calc(2.75rem*var(--fit))] place-items-center rounded-full text-fg" disabled={reading} aria-label={L('Ask')} title={L('Ask')}>
                  <svg className="size-[calc(18px*var(--fit))]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                    <path d="M12 19V5M5 12l7-7 7 7" />
                  </svg>
                </button>
              </Metal>
            </div>
          </div>
        </form>
      </Beam>
    </div>
  )
}

function Cross({ size }: { size: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden>
      <path d="M6 6l12 12M18 6 6 18" />
    </svg>
  )
}

/** What KOCHERLA said and did about the latest question. Not there until something was asked. */
function Answer({ talk, theme, turn, close, openTalk }: { talk: Talk; theme: Theme; turn: Line[]; close: () => void; openTalk: () => void }) {
  const L = useT()
  const lang = useLang()
  const box = useRef<HTMLDivElement>(null)
  const { lines, view, error, pending, connLost } = talk
  const busy = view === 'thinking' || view === 'speaking'

  useEffect(() => {
    box.current?.scrollTo({ top: box.current.scrollHeight })
  }, [lines, pending])

  // nothing to show: no question yet, the answer was closed, the question was stopped before an answer, or
  // only an alarm is being spoken (it has its own card)
  if (!turn.some((l) => l.role === 'assistant') && !(busy && (view === 'thinking' || turn.length)) && !error && !pending && !connLost) return null
  const small = 'btn-ghost indic min-h-10 shrink-0 !px-3.5 !py-1 !text-[13px] pointer-coarse:min-h-11'
  return (
    <section className="panel fade-up flex max-h-[min(calc(46vh/var(--fit)),420px)] items-start gap-2 overflow-hidden max-sm:flex-col-reverse max-sm:gap-0" aria-label={L('Answer')}>
      <div className="flex max-h-[inherit] min-h-0 min-w-0 flex-1 items-start self-stretch">
        {/* moves while KOCHERLA thinks or speaks, and rests beside the answer */}
        <ThinkingOrb state="composing" size={64} theme={theme} paused={!busy} className="my-1 ml-4 shrink-0" aria-hidden />
        <div ref={box} className="max-h-[inherit] min-h-0 min-w-0 flex-1 space-y-2 overflow-y-auto py-[22px] pl-3.5 pr-3" aria-live="polite" aria-busy={busy}>
          {turn.map((l) =>
            l.role === 'user' ? null : l.role === 'system' ? (
              <p key={l.id} className="indic text-[13px] text-muted">
                {l.text}
              </p>
            ) : (
              <div key={l.id} lang={l.lang}>
                {l.text && <p className="indic whitespace-pre-wrap break-words">{l.text}</p>}
                {l.links && <Links links={l.links} />}
                {l.email && (
                  <div className="mt-2">
                    <EmailCard draft={l.email} onClose={() => talk.closeEmail(l.id)} />
                  </div>
                )}
              </div>
            ),
          )}
          {view === 'thinking' && !turn.some((l) => l.role === 'assistant' && l.text) && <p className="indic text-muted">{t('thinking', lang)}</p>}
          <ConfirmBox talk={talk} />
          {error && (
            <p role="alert" className="break-words text-sm font-medium">
              {error}
            </p>
          )}
          {connLost && <p className="indic text-sm text-muted">{L('Reconnecting to the local KOCHERLA service…')}</p>}
        </div>
      </div>
      <div className="flex shrink-0 gap-1.5 px-2 py-4 max-sm:self-end max-sm:pb-0 max-sm:pt-2">
        {busy && (
          <button className={small} onClick={() => talk.client.current?.interrupt()}>
            {L('Stop')}
          </button>
        )}
        <button className={small} onClick={openTalk}>
          {L('Open conversation')}
        </button>
        <button className="btn-ghost size-10 shrink-0 !p-0 pointer-coarse:size-11" onClick={close} aria-label={L('Close')} title={L('Close')}>
          <Cross size={14} />
        </button>
      </div>
    </section>
  )
}
