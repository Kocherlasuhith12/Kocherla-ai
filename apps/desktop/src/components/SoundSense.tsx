import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { api, onThisPc, runTool, type ToolResult } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import { ErrorText, Section } from './ui'

/** GET /api/sound-sense */
interface Sense {
  on: boolean
  hearing: boolean // the room's sound is coming in now
  doorbell: { learned: number; lesson: { left_s: number; rings: number } | null }
  whistles: { count: number; at: number | null; target: number }
  fan: { learned: number; state: '' | 'usual' | 'rattle' | 'whine'; degrees: number | null }
  heard: { kind: string; at: number }[]
}

const KINDS: Record<string, string> = {
  doorbell: 'Doorbell',
  whistle: 'Cooker’s whistle',
  rattle: 'A new rattle',
  whine: 'A new whine',
  hot: 'Laptop too hot',
}
const PROBLEMS: Record<string, string> = {
  sound_no_mic: 'It can’t hear the room right now. Check that the microphone is connected and allowed.',
  sound_download_failed: 'It could not be downloaded. Check the internet connection and try again.',
}

/** Sound Sense on the Reminders page: on or off, the doorbell, the cooker, the fan and what it heard last. */
export function SoundSense() {
  const L = useT()
  const f = useFmt()
  const [s, setS] = useState<Sense | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [offer, setOffer] = useState<string | null>(null) // the download that waits for a yes
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    if (onThisPc) return api.get<Sense>('/api/sound-sense').then(setS).catch(() => {})
  }, [])
  const lesson = s?.doorbell.lesson
  const teaching = !!lesson
  useEffect(() => {
    void load()
    const poll = setInterval(load, teaching ? 1000 : 5000) // it is switched and taught by voice as well
    return () => clearInterval(poll)
  }, [load, teaching])
  if (!s) return null // also on an iPad or phone: the computer listens

  const act = async (request: () => Promise<ToolResult>) => {
    setErr(null)
    setBusy(true)
    try {
      const r = await request()
      setOffer(r.status === 'needs_confirmation' ? (r.action_id ?? null) : null)
      if (r.status === 'error' || r.status === 'unverified') setErr(r.code && PROBLEMS[r.code] ? L(PROBLEMS[r.code]) : r.error || r.verification || L('It was not saved.'))
    } catch (e) {
      setOffer(null)
      setErr(e instanceof Error ? e.message : String(e))
    }
    setBusy(false)
    await load()
  }
  const button = (label: string, tool: string, args: Record<string, unknown>) => (
    <button className="btn-ghost min-h-11 shrink-0 !px-3 text-xs" disabled={busy} onClick={() => void act(() => runTool(tool, args))}>
      {L(label)}
    </button>
  )
  const { doorbell, whistles, fan } = s
  const fanSays =
    fan.learned < 100
      ? L('Learning its usual sound: {n}%', { n: fan.learned })
      : L({ usual: 'Sounds as usual', rattle: 'A new rattle', whine: 'A new whine', '': 'Not heard yet' }[fan.state])

  return (
    <Section title={L('Sound Sense')} action={s.on && <span className="chip shrink-0">{s.hearing ? L('Listening now') : L('Waiting for the microphone')}</span>}>
      <button
        role="switch"
        aria-checked={s.on}
        disabled={busy}
        onClick={() => void act(() => runTool('sound_sense', { on: !s.on }))}
        className="flex min-h-11 items-center gap-2.5 rounded-full text-left text-sm text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal"
      >
        <span className="switch" />
        {L('Listen for these sounds')}
      </button>
      <p className="indic mt-1 text-xs text-muted">
        {L('It listens all the time while KOCHERLA is open, and tells you about the doorbell, the pressure cooker and the laptop’s fan. The microphone stays on for that. Nothing is recorded; only the times are kept.')}
      </p>
      {offer && (
        <div className="mt-3 rounded-xl border border-line bg-contrast/[0.02] p-3">
          <p className="indic text-sm">{L('It needs a small sound model, 6 MB from the internet. Download it?')}</p>
          <div className="mt-2 flex gap-2">
            <button className="btn-primary min-h-11" disabled={busy} onClick={() => void act(() => api.post<ToolResult>('/api/tools/confirm', { action_id: offer, approve: true }))}>
              {busy ? L('Downloading…') : L('Download')}
            </button>
            <button className="btn-ghost min-h-11" disabled={busy} onClick={() => void act(() => api.post<ToolResult>('/api/tools/confirm', { action_id: offer, approve: false }))}>
              {L('Not now')}
            </button>
          </div>
        </div>
      )}
      <div className="mt-3 empty:hidden">
        <ErrorText error={err} />
      </div>

      {s.on && (
        <ul className="mt-2 divide-y divide-line">
          <Row
            name={L('Doorbell')}
            says={
              lesson
                ? L('Ring it twice, a few seconds apart. {n} s left, heard {k} of 2.', { n: Math.min(60, lesson.left_s), k: Math.min(2, lesson.rings) })
                : doorbell.learned
                  ? L('Knows yours')
                  : L('Knows only common ones so far')
            }
          >
            {lesson
              ? button('Cancel', 'sound_doorbell', { action: 'cancel' })
              : doorbell.learned
                ? button('Forget', 'sound_doorbell', { action: 'forget' })
                : button('Teach it yours', 'sound_doorbell', { action: 'learn' })}
          </Row>
          <Row
            name={L('Pressure cooker')}
            says={
              (!whistles.count || !whistles.at
                ? L('No whistle yet')
                : whistles.count === 1
                  ? L('1 whistle, at {time}', { time: f.time(whistles.at) })
                  : L('{n} whistles, the last at {time}', { n: whistles.count, time: f.time(whistles.at) })) +
              (whistles.target ? ` · ${L('tells you after {n}', { n: whistles.target })}` : '')
            }
          >
            {whistles.count > 0 && button('Count again', 'sound_whistles', { action: 'reset' })}
          </Row>
          <Row name={L('Laptop’s fan (experimental)')} says={fanSays + (fan.degrees ? ` · ${Math.round(fan.degrees)} °C` : '')}>
            {fan.learned === 100 && button('Learn again', 'sound_fan', { action: 'relearn' })}
          </Row>
        </ul>
      )}
      {s.heard.length > 0 && (
        <>
          <p className="label mt-3">{L('Last heard')}</p>
          <ul className="indic mt-1 space-y-0.5 text-xs text-muted">
            {s.heard.map((h) => (
              <li key={`${h.kind}${h.at}`}>
                {L(KINDS[h.kind] ?? h.kind)} · <span className="tabular-nums">{f.dateTime(h.at)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="indic mt-3 text-[11px] text-subtle">{L('Say “learn my doorbell”, “tell me after 3 whistles” or “did the doorbell ring”.')}</p>
    </Section>
  )
}

function Row({ name, says, children }: { name: string; says: string; children?: ReactNode }) {
  return (
    <li className="flex min-h-14 items-center justify-between gap-3 py-2">
      <div className="indic min-w-0">
        <p className="text-sm">{name}</p>
        <p className="text-xs text-muted">{says}</p>
      </div>
      {children}
    </li>
  )
}
