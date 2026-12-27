import { useEffect, useRef, useState } from 'react'
import { api, kindName, type Reminder } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import { KindIcon } from './KindIcon'

/**
 * Shows an alert, with a short chime, when an alarm, timer or reminder goes off.
 * The backend marks it as gone off and speaks it to an open voice session; this makes
 * it visible on every page too. Ones that went off before the page was opened are not
 * shown again.
 */
export function ReminderAlert({ chime }: { chime: boolean }) {
  const L = useT()
  const f = useFmt()
  const [due, setDue] = useState<Reminder[]>([])
  const seen = useRef<Set<string> | null>(null)

  useEffect(() => {
    let stopped = false
    const check = async () => {
      try {
        const all = await api.get<Reminder[]>('/api/reminders')
        const fired = all.filter((r) => r.fired)
        if (seen.current === null) {
          seen.current = new Set(fired.map((r) => r.id))
          return
        }
        const fresh = fired.filter((r) => !seen.current!.has(r.id))
        fresh.forEach((r) => seen.current!.add(r.id))
        if (fresh.length && !stopped) {
          setDue((d) => [...d, ...fresh].slice(-5))
          if (chime) playChime()
        }
      } catch {
        /* the service is restarting: try again next time */
      }
    }
    void check()
    const id = setInterval(check, 3000)
    return () => {
      stopped = true
      clearInterval(id)
    }
  }, [chime])

  if (!due.length) return null
  return (
    <div className="pointer-events-none fixed right-4 top-4 z-50 flex w-80 flex-col gap-2" aria-live="assertive">
      {due.map((r) => {
        const k = r.kind ?? 'reminder'
        return (
          <div key={r.id} role="alert" className="fade-up pointer-events-auto flex items-start gap-3 rounded-2xl border border-saffron/40 bg-surface p-4 shadow-xl">
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-saffron/15 text-saffron" aria-hidden>
              <KindIcon kind={k} />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-fg">
                {kindName(k, L)} · {f.time(r.due_at)}
              </p>
              {r.text && r.text !== 'Alarm' && r.text !== 'Timer' && <p className="indic mt-0.5 text-sm text-muted">{r.text}</p>}
            </div>
            <button className="btn-primary shrink-0 !px-3 !py-1 text-xs" onClick={() => setDue((d) => d.filter((x) => x.id !== r.id))}>
              {L('OK')}
            </button>
          </div>
        )
      })}
    </div>
  )
}

/** Three soft beeps with Web Audio (no sound file needed). */
function playChime() {
  try {
    const ctx = new AudioContext()
    ;[0, 0.45, 0.9].forEach((t) => {
      const o = ctx.createOscillator()
      const g = ctx.createGain()
      o.type = 'sine'
      o.frequency.value = 880
      g.gain.setValueAtTime(0.0001, ctx.currentTime + t)
      g.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + t + 0.03)
      g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + t + 0.35)
      o.connect(g).connect(ctx.destination)
      o.start(ctx.currentTime + t)
      o.stop(ctx.currentTime + t + 0.4)
    })
    setTimeout(() => void ctx.close(), 2000)
  } catch {
    /* audio not available */
  }
}
