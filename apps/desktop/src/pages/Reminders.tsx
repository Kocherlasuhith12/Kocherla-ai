import { useEffect, useState } from 'react'
import { api, kindName, runTool, type Reminder, type ReminderKind as Kind, type ToolResult } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import { Empty, ErrorText, Section } from '../components/ui'
import { KindIcon } from '../components/KindIcon'
import { Segmented } from '../components/Segmented'
import { SoundSense } from '../components/SoundSense'

const kindOf = (r: Reminder): Kind => r.kind ?? 'reminder'

/** Alarms, timers and reminders: the same list KOCHERLA fills when you ask by voice. */
export function RemindersPage() {
  const L = useT()
  const f = useFmt()
  const [items, setItems] = useState<Reminder[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [kind, setKind] = useState<Kind>('alarm')
  const [alarmAt, setAlarmAt] = useState('07:00')
  const [timerMin, setTimerMin] = useState('10')
  const [remindAt, setRemindAt] = useState(() => localInput(Date.now() + 60 * 60 * 1000))
  const [label, setLabel] = useState('')
  const [now, setNow] = useState(() => Date.now())
  const [alerts, setAlerts] = useState<boolean | null>(null) // does KOCHERLA speak up by itself

  const load = () => {
    void api.get<{ on: boolean }>('/api/alerts').then((a) => setAlerts(a.on)).catch(() => {})
    return api.get<Reminder[]>('/api/reminders').then(setItems).catch((e) => setErr(e.message))
  }
  useEffect(() => {
    void load()
    const poll = setInterval(load, 5000) // picks up alarms set by voice and ones that have gone off
    const tick = setInterval(() => setNow(Date.now()), 1000) // live countdowns
    window.addEventListener('focus', load)
    return () => {
      clearInterval(poll)
      clearInterval(tick)
      window.removeEventListener('focus', load)
    }
  }, [])

  const upcoming = (items ?? []).filter((r) => !r.fired).sort((a, b) => a.due_at - b.due_at)
  const past = (items ?? []).filter((r) => r.fired).sort((a, b) => b.due_at - a.due_at)

  const add = async () => {
    setErr(null)
    let res: ToolResult
    try {
      if (kind === 'alarm') res = await runTool('set_alarm', { at: alarmAt, label: label.trim() })
      else if (kind === 'timer') {
        const m = Number(timerMin)
        if (!(m >= 0.1 && m <= 1440)) return setErr(L('A timer can be from 0.1 to 1440 minutes (24 hours).'))
        res = await runTool('set_timer', { minutes: m, label: label.trim() })
      } else {
        if (!label.trim()) return setErr(L('Write what to remind you about.'))
        const minutes = Math.ceil((new Date(remindAt).getTime() - Date.now()) / 60000)
        if (!(minutes >= 1 && minutes <= 43200)) return setErr(L('Pick a time between 1 minute and 30 days from now.'))
        res = await runTool('set_reminder', { text: label.trim(), minutes })
      }
    } catch (e) {
      return setErr(e instanceof Error ? e.message : String(e))
    }
    if (res.status !== 'ok') return setErr(res.error || res.verification || L('It was not saved.'))
    setLabel('')
    await load()
  }

  const cancel = async (r: Reminder) => {
    const what = kindName(kindOf(r), L)
    if (!confirm(L('Cancel this {what}: “{text}” at {time}?', { what, text: r.text, time: f.time(r.due_at) }))) return
    setErr(null)
    try {
      await api.del(`/api/reminders/${r.id}`)
      await load()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }

  const switchAlerts = async () => {
    setErr(null)
    try {
      const res = await runTool('alerts_set', { on: !alerts })
      if (res.status === 'ok') setAlerts(!alerts)
      else setErr(res.error || res.verification || L('It was not saved.'))
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }

  const row = (r: Reminder, isPast = false) => {
    const k = kindOf(r)
    const soon = !isPast && r.due_at - now / 1000 < 3600
    return (
      <li key={r.id} className="flex items-center gap-3 rounded-xl px-2 py-2.5 transition hover:bg-contrast/[0.03]">
        <span className={`grid size-9 shrink-0 place-items-center rounded-full ${isPast ? 'bg-contrast/[0.05] text-subtle' : 'bg-teal/15 text-teal'}`} aria-hidden>
          <KindIcon kind={k} />
        </span>
        <div className="min-w-0 flex-1">
          <p className={`indic text-sm ${isPast ? 'text-muted' : 'text-fg'}`}>
            <span className={`font-semibold tabular-nums ${isPast ? '' : 'text-base'}`}>{f.time(r.due_at)}</span>
            <span className="text-subtle"> · {f.date(r.due_at)}</span>
          </p>
          <p className="indic truncate text-xs text-muted">
            {kindName(k, L)}
            {r.text && r.text !== 'Alarm' && r.text !== 'Timer' && ` · ${r.text}`}
          </p>
        </div>
        {!isPast && <span className={`chip shrink-0 tabular-nums ${soon ? 'border-saffron/40 text-saffron' : ''}`}>{f.until(r.due_at)}</span>}
        <button
          className={`${isPast ? 'btn-ghost' : 'btn-danger'} shrink-0 !px-2.5 !py-1 text-xs`}
          onClick={() => (isPast ? api.del(`/api/reminders/${r.id}`).then(load) : cancel(r))}
          aria-label={isPast ? L('Remove from history') : L('Cancel {what} at {time}', { what: kindName(k, L), time: f.time(r.due_at) })}
        >
          {isPast ? L('Remove') : L('Cancel')}
        </button>
      </li>
    )
  }

  const TABS: { id: Kind; label: string }[] = [
    { id: 'alarm', label: L('Alarm') },
    { id: 'timer', label: L('Timer') },
    { id: 'reminder', label: L('Reminder') },
  ]

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <div className="space-y-4">
        <Section
          title={L('Upcoming')}
          subtitle={L('Alarms, timers and reminders, stored only on this device.')}
          action={items && <span className="chip shrink-0">{L('{n} set', { n: upcoming.length })}</span>}
        >
          <ErrorText error={err} />
          <form
            className="mb-4 space-y-3 rounded-xl border border-line bg-contrast/[0.02] p-3"
            onSubmit={(e) => {
              e.preventDefault()
              void add()
            }}
          >
            <Segmented label={L('What to set')} value={kind} options={TABS} onChange={setKind} />
            <div className="flex flex-wrap gap-2">
              {kind === 'alarm' && (
                <input type="time" className="input !w-36 tabular-nums" value={alarmAt} onChange={(e) => setAlarmAt(e.target.value)} required aria-label={L('Alarm time')} />
              )}
              {kind === 'timer' && (
                <label className="flex items-center gap-2 text-sm text-muted">
                  <input
                    type="number"
                    className="input !w-24 tabular-nums"
                    min={0.1}
                    max={1440}
                    step="any"
                    value={timerMin}
                    onChange={(e) => setTimerMin(e.target.value)}
                    required
                    aria-label={L('Minutes')}
                  />
                  {L('minutes')}
                </label>
              )}
              {kind === 'reminder' && (
                <input type="datetime-local" className="input !w-auto tabular-nums" value={remindAt} onChange={(e) => setRemindAt(e.target.value)} required aria-label={L('Remind me at')} />
              )}
              <input
                className="input indic min-w-40 flex-1"
                maxLength={kind === 'reminder' ? 300 : 60}
                placeholder={kind === 'reminder' ? L('Remind me to… (e.g. call Amma)') : L('Label (optional), e.g. Wake up')}
                value={label}
                onChange={(e) => setLabel(e.target.value)}
                aria-label={L('Label')}
              />
              <button className="btn-primary">{kind === 'alarm' ? L('Set alarm') : kind === 'timer' ? L('Start timer') : L('Add reminder')}</button>
            </div>
            {kind === 'alarm' && <p className="text-[11px] text-subtle">{L('If that time has already passed today, the alarm is set for tomorrow.')}</p>}
          </form>
          {!items ? (
            <Empty>{L('Loading…')}</Empty>
          ) : upcoming.length === 0 ? (
            <Empty>{L('Nothing set. Add one above, or say “set an alarm for 6:30 am”.')}</Empty>
          ) : (
            <ul>{upcoming.map((r) => row(r))}</ul>
          )}
        </Section>

        {past.length > 0 && (
          <Section
            title={L('Gone off ({n})', { n: past.length })}
            action={
              <button
                className="btn-ghost shrink-0 text-xs"
                onClick={() => confirm(L('Clear all {n} past alarms and reminders?', { n: past.length })) && api.del('/api/reminders?past=true').then(load)}
              >
                {L('Clear history')}
              </button>
            }
          >
            <ul>{past.slice(0, 30).map((r) => row(r, true))}</ul>
          </Section>
        )}
      </div>

      <div className="space-y-4">
        <Section title={L('Alerts')}>
          <button
            role="switch"
            aria-checked={!!alerts}
            disabled={alerts === null}
            onClick={() => void switchAlerts()}
            className="flex min-h-11 items-center gap-2.5 rounded-full text-left text-sm text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal"
          >
            <span className="switch" />
            {L('Speak up by itself')}
          </button>
          <p className="indic mt-1 text-xs text-muted">
            {L('When the laptop’s battery is down to 15% and not charging, 5 minutes before a reminder, and when the internet goes or comes back.')}
          </p>
        </Section>

        <SoundSense />

        <Section title={L('Say it')} subtitle={L('Alarms, timers and reminders work by voice in all three languages.')}>
          <dl className="space-y-3 text-sm">
            {TIPS.map(([what, examples]) => (
              <div key={what}>
                <dt className="label mb-1">{L(what)}</dt>
                {examples.map((x) => (
                  <dd key={x} className="indic text-muted">
                    “{x}”
                  </dd>
                ))}
              </div>
            ))}
          </dl>
          <p className="mt-4 text-[11px] text-subtle">
            {L('When one goes off, KOCHERLA says it aloud on the Voice Assistant page and shows an alert with a chime on every other page. KOCHERLA must be open: it cannot wake a sleeping computer. A reminder by voice needs a time, such as “in 10 minutes” or “at 6 pm”.')}
          </p>
        </Section>
      </div>
    </div>
  )
}

const TIPS: [string, string[]][] = [
  ['Alarm', ['set an alarm for 6:30 am', 'ఉదయం ఆరు గంటలకి అలారం పెట్టు', 'सुबह 6 बजे का अलार्म लगाओ']],
  ['Timer', ['set a timer for 5 minutes', 'ఐదు నిమిషాలు టైమర్ పెట్టు', 'दस मिनट का टाइमर लगाओ']],
  ['Reminder', ['remind me in 20 minutes to call Amma', 'అమ్మకి ఫోన్ చేయాలని 20 నిమిషాల్లో గుర్తు చేయి',
    '20 मिनट बाद याद दिलाना कि मम्मी को फ़ोन करना है']],
  ['Read them back', ['what are my reminders', 'నా అలారాలు ఏమున్నాయి', 'मेरे रिमाइंडर दिखाओ']],
]

/** Value for <input type="datetime-local"> in local time. */
function localInput(ms: number) {
  const d = new Date(ms)
  d.setSeconds(0, 0)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}
