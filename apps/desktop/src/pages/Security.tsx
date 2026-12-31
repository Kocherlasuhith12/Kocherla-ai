import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { api, ApiError, type ToolResult } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import type { DevicePermission, Mode, OpenSession, Policies, SecurityDevice, SecurityOverview } from '../lib/security'
import { Empty, ErrorText, Section, Stat } from '../components/ui'

type L = ReturnType<typeof useT>

const DEVICE_PERMISSIONS: { id: DevicePermission; label: string; hint: string }[] = [
  { id: 'voice', label: 'Talk and type', hint: 'Use the assistant from this device' },
  { id: 'actions', label: 'Do things on this PC', hint: 'Open apps, control music, use your phone' },
  { id: 'data', label: 'Personal data', hint: 'Conversations, memories, notes, reminders, tasks and contacts' },
  { id: 'settings', label: 'Change settings', hint: 'Models, permissions of tools, routines, exporting and erasing data' },
]

const sessionName = (s: OpenSession, L: L) =>
  s.kind === 'voice' ? L('assistant open') : s.kind === 'phone' ? L('phone connection') : s.kind === 'music' ? L('music page open') : L('page open')

const HISTORY: Record<string, string> = {
  paired: 'paired',
  removed: 'removed',
  disconnected: 'disconnected',
  allowed: 'allowed again',
  permissions: 'permissions changed',
  expired: 'removed: not used for long',
}

/** Who is connected, what is allowed, what was refused, and the emergency stop (backend/security/center.py). */
export function SecurityPage({ available, onChange, onOpenTools }: { available: boolean; onChange: () => void; onOpenTools: () => void }) {
  const L = useT()
  const f = useFmt()
  const [o, setO] = useState<SecurityOverview | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const load = useCallback(async () => setO(await api.get<SecurityOverview>('/api/security/overview')), [])

  useEffect(() => {
    if (!available) return
    // 404: the page is newer than the service that is still running
    load().catch((e) => setErr(e instanceof ApiError && e.status === 404 ? 'Restart KOCHERLA to finish its update.' : e.message))
    const id = setInterval(() => load().catch(() => {}), 5000)
    return () => clearInterval(id)
  }, [available, load])

  const run = async (fn: () => Promise<string | void>) => {
    setErr(null)
    setMsg(null)
    setBusy(true)
    try {
      setMsg((await fn()) || null)
      await load()
      onChange()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (!available) return <Empty>{L('The Security page belongs to your computer. Open KOCHERLA there to see it.')}</Empty>
  if (!o) return <ErrorText error={err} />

  const connected = o.devices.filter((d) => d.connected)
  const unseen = o.events.filter((e) => !e.seen)
  const saved = o.credentials.filter((c) => c.state !== 'none')
  return (
    <div className="space-y-6">
      <Section
        title={L('Security status')}
        subtitle={L('KOCHERLA sees what reaches KOCHERLA itself: its own connections, and the actions it is asked to do. It does not watch your network, your files or what other programs do.')}
        action={<LevelChip level={o.level} L={L} />}
      >
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Stat label={L('Connected devices')} value={`${connected.length} / ${o.devices.length}`} hint={L('connected now / paired')} />
          <Stat label={L('New alerts')} value={unseen.length} />
          <Stat label={L('Saved keys')} value={saved.length} hint={L('keys and sign-ins for the online services you use')} />
          <Stat label={L('Automation')} value={o.stopped ? L('Stopped') : L('On')} />
        </div>
        <ul className="mt-4 space-y-1 text-sm">
          {o.checks.map((c) => (
            <li key={c.id} className={c.ok ? 'text-muted' : 'text-saffron'}>
              <span aria-hidden className={c.ok ? 'text-teal' : ''}>
                {c.ok ? '✓ ' : '• '}
              </span>
              {checkText(c.id, c.ok, c.values, L)}
            </li>
          ))}
          {o.sensors_now.map((s) => (
            <li key={s.sensor + s.app} className="text-saffron">
              • {L('The {sensor} is in use now by {app}', { sensor: L(s.sensor), app: s.app })}
            </li>
          ))}
        </ul>
        <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-line pt-4">
          {o.stopped ? (
            <>
              <button className="btn-primary" disabled={busy} onClick={() => void run(async () => void (await api.post('/api/security/resume')))}>
                {L('Turn automation back on')}
              </button>
              <p className="text-sm text-muted">
                {L('Stopped {when} from {by}. KOCHERLA still talks with you, but does nothing until you turn it back on.', { when: f.dateTime(o.stopped.at), by: o.stopped.by })}
              </p>
            </>
          ) : (
            <>
              <button
                className="btn-danger"
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    const r = await api.post<ToolResult>('/api/security/stop')
                    const halted = (r.result?.halted as string[] | undefined) ?? []
                    return halted.length ? L('Stopped: {what}.', { what: halted.join(', ') }) : L('Automation is stopped. Nothing was running.')
                  })
                }
              >
                {L('Emergency stop')}
              </button>
              <p className="text-sm text-muted">
                {L('Ends running routines, typing, music, downloads and waiting questions, and refuses new commands until you turn it back on. You can also say “stop all running automations”.')}
              </p>
            </>
          )}
        </div>
        {msg && <p className="mt-3 text-sm text-teal">{msg}</p>}
        <div className="mt-3">
          <ErrorText error={err} />
        </div>
      </Section>

      <Section title={L('Devices')} subtitle={L('Devices you paired. A disconnected device stays paired but cannot get in until you allow it again. Pair new ones in Settings or on the Mobile Companion page.')}>
        <ul className="divide-y divide-line rounded-xl border border-line">
          <li className="flex flex-wrap items-center justify-between gap-3 px-3 py-3 text-sm">
            <span>
              <span className="font-medium text-fg">{L('This computer')}</span>
              <span className="ml-2 text-xs text-muted">
                {o.local_sessions.length ? o.local_sessions.map((s) => sessionName(s, L)).join(' · ') : L('nothing open')}
              </span>
            </span>
            <span className="chip border-teal/40 text-teal">{L('trusted')}</span>
          </li>
          {o.devices.map((d) => (
            <DeviceRow key={d.id} d={d} busy={busy} run={run} />
          ))}
        </ul>
        {o.devices.length === 0 && <Empty>{L('No device is paired.')}</Empty>}
      </Section>

      <Section
        title={L('Alerts and activity')}
        subtitle={o.watching_since ? L('Recorded since {when}, on this computer only.', { when: f.dateTime(o.watching_since) }) : undefined}
        action={
          unseen.length > 0 ? (
            <button className="btn-ghost text-xs" disabled={busy} onClick={() => void run(async () => void (await api.post('/api/security/events/seen')))}>
              {L('Mark all as seen')}
            </button>
          ) : undefined
        }
      >
        {o.events.length === 0 ? (
          <Empty>{L('Nothing to report.')}</Empty>
        ) : (
          <ul className="max-h-96 divide-y divide-line overflow-y-auto">
            {o.events.map((e) => (
              <li key={e.id} className="flex items-start gap-3 py-2 text-sm">
                <span
                  aria-hidden
                  className={`mt-1.5 size-1.5 shrink-0 rounded-full ${e.severity === 'warning' ? 'bg-kumkum' : e.severity === 'notice' ? 'bg-saffron' : 'bg-contrast/25'}`}
                />
                <span className={`min-w-0 flex-1 break-words ${e.seen ? 'text-muted' : 'font-medium text-fg'}`}>{e.text}</span>
                <span className="shrink-0 text-xs text-subtle" title={f.dateTime(e.last_ts)}>
                  {f.ago(e.last_ts)}
                </span>
              </li>
            ))}
          </ul>
        )}
        <button className="mt-3 text-sm text-muted underline" onClick={onOpenTools}>
          {L('Every single action is in the audit log')}
        </button>
      </Section>

      <Section
        title={L('What KOCHERLA may do')}
        subtitle={L('For voice, typing, routines and paired devices. “Ask first” asks every time. Sensitive actions, such as calls and deleting, always ask, whatever you choose here.')}
      >
        <div className="grid gap-x-8 md:grid-cols-2">
          {o.categories.map((c) => (
            <label key={c.id} className="flex items-center justify-between gap-3 border-b border-line py-2 text-sm">
              <span className={c.mode === 'block' ? 'text-subtle line-through' : 'text-fg'}>{L(c.name)}</span>
              <select
                className="input !w-32 shrink-0 !py-1 text-xs"
                value={c.mode}
                disabled={busy}
                onChange={(e) => {
                  const mode = e.target.value as Mode
                  void run(async () => void (await api.put('/api/security/permissions', { [c.id]: mode })))
                }}
              >
                <option value="allow">{L('Allow')}</option>
                <option value="ask">{L('Ask first')}</option>
                <option value="block">{L('Block')}</option>
              </select>
            </label>
          ))}
        </div>
      </Section>

      <PolicyBox o={o} busy={busy} run={run} />

      <Section
        title={L('Keys and sign-ins')}
        subtitle={L('Stored on this computer, encrypted by Windows for your account, and never shown again. A program that runs under your own Windows account could still ask Windows for them.')}
      >
        <ul className="divide-y divide-line rounded-xl border border-line">
          {o.credentials.map((c) => (
            <li key={c.id} className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
              <span className="text-fg">{L(c.name)}</span>
              <span className="flex items-center gap-2">
                <span className={`chip ${c.state === 'encrypted' ? 'border-teal/40 text-teal' : c.state === 'none' ? '' : 'border-saffron/40 text-saffron'}`}>
                  {c.state === 'encrypted'
                    ? L('saved, encrypted')
                    : c.state === 'plain'
                      ? L('saved, not encrypted')
                      : c.state === 'unreadable'
                        ? L('cannot be read here: enter it again')
                        : L('not set')}
                </span>
                {c.state !== 'none' && (
                  <button
                    className="btn-ghost !px-3 !py-1 text-xs"
                    disabled={busy}
                    onClick={() => {
                      if (!confirm(L('Remove “{n}”? The feature that uses it stops working until you enter it again.', { n: c.name }))) return
                      void run(async () => {
                        await api.del(`/api/security/credentials/${c.id}`)
                        return L('Removed here. If the key may have leaked, also delete it on the website that gave it to you.')
                      })
                    }}
                  >
                    {L('Remove')}
                  </button>
                )}
              </span>
            </li>
          ))}
          <li className="flex items-center justify-between gap-3 px-3 py-2 text-sm">
            <span>
              <span className="text-fg">{L('KOCHERLA’s local key')}</span>
              <span className="ml-2 text-xs text-muted">{L('other programs on this computer need it to talk to KOCHERLA')}</span>
            </span>
            <button
              className="btn-ghost shrink-0 !px-3 !py-1 text-xs"
              disabled={busy}
              onClick={() => {
                if (!confirm(L('Replace the local key? Programs that use it, such as Open WebUI, lose access until they are restarted.'))) return
                void run(async () => {
                  await api.post('/api/security/local-key/renew')
                  return L('The local key was replaced.')
                })
              }}
            >
              {L('Replace')}
            </button>
          </li>
        </ul>
      </Section>

      <Section title={L('Pairing history')} subtitle={L('Every device that was paired, disconnected, allowed again or removed.')}>
        {o.history.length === 0 ? (
          <Empty>{L('No device has been paired yet.')}</Empty>
        ) : (
          <ul className="max-h-80 divide-y divide-line overflow-y-auto">
            {o.history.map((h) => (
              <li key={h.id} className="flex items-baseline gap-3 py-2 text-sm">
                <span className="min-w-0 flex-1">
                  <span className="text-fg">{h.name || L('a device')}</span> <span className="text-muted">{L(HISTORY[h.event] ?? h.event)}</span>
                  {h.detail && <span className="text-xs text-subtle"> ({h.detail})</span>}
                </span>
                <span className="shrink-0 text-xs text-subtle">{f.dateTime(h.ts)}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  )
}

function LevelChip({ level, L }: { level: SecurityOverview['level']; L: L }) {
  if (level === 'stopped') return <span className="chip shrink-0 border-saffron/40 text-saffron">{L('automation stopped')}</span>
  if (level === 'attention') return <span className="chip shrink-0 border-kumkum/40 text-kumkum">{L('look at the alerts')}</span>
  return <span className="chip shrink-0 border-teal/40 text-teal">{L('no new alerts')}</span>
}

function checkText(id: string, ok: boolean, v: Record<string, number | boolean>, L: L): string {
  if (id === 'local_only')
    return ok ? L('The main service answers this computer only') : L('The main service can be reached from other computers: KOCHERLA_HOST is changed')
  if (id === 'keys')
    return !v.of ? L('No keys are saved') : ok ? L('All saved keys are encrypted') : L('{n} of {of} saved keys are encrypted', { n: Number(v.n), of: Number(v.of) })
  if (id === 'asks_first') return L('{n} sensitive actions ask before they run', { n: Number(v.n) })
  if (id === 'sharing') return v.on ? L('iPad & phone access is on: only paired devices get in') : L('iPad & phone access is off')
  if (id === 'pairing_open') return L('A pairing code is open now: it works once and ends after 5 minutes')
  return id
}

type Run = (fn: () => Promise<string | void>) => Promise<void>

function DeviceRow({ d, busy, run }: { d: SecurityDevice; busy: boolean; run: Run }) {
  const L = useT()
  const f = useFmt()
  const url = `/api/security/devices/${d.id}`
  return (
    <li className="space-y-3 px-3 py-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <span className="min-w-0">
          <span className="font-medium text-fg">{d.name}</span>
          <span className="ml-2 text-xs text-muted">
            {d.kind === 'android_app' ? L('Companion app') : L('browser')} · {L('last used {a}', { a: f.ago(d.last_seen) })}
            {d.address && ` · ${d.address}`}
          </span>
        </span>
        <span className="flex flex-wrap items-center gap-2">
          {d.blocked ? (
            <span className="chip border-kumkum/40 text-kumkum">{L('kept out')}</span>
          ) : d.connected ? (
            <span className="chip border-teal/40 text-teal">{L('connected')}</span>
          ) : (
            <span className="chip">{L('not connected')}</span>
          )}
          {d.blocked ? (
            <Small disabled={busy} onClick={() => void run(async () => void (await api.post(`${url}/allow`)))}>
              {L('Allow again')}
            </Small>
          ) : (
            <Small
              disabled={busy}
              onClick={() => {
                if (!confirm(L('Disconnect {n}? It stays paired, but cannot get in until you allow it again.', { n: d.name }))) return
                void run(async () => {
                  const r = await api.post<{ device: string; verification: string }>(`${url}/disconnect`)
                  return `${r.device}: ${r.verification}.`
                })
              }}
            >
              {L('Disconnect')}
            </Small>
          )}
          <Small
            disabled={busy}
            onClick={() => {
              if (!confirm(L('Remove {n}? It will be disconnected at once and must pair again to connect.', { n: d.name }))) return
              void run(async () => void (await api.del(`/api/lan/devices/${d.id}`)))
            }}
          >
            {L('Remove')}
          </Small>
        </span>
      </div>
      {d.sessions.length > 0 && (
        <ul className="space-y-1 text-xs text-muted">
          {d.sessions.map((s) => (
            <li key={s.id} className="flex items-center gap-2">
              {sessionName(s, L)} · {L('since {t}', { t: f.time(s.since) })}
              <button
                className="underline"
                disabled={busy}
                title={L('It may connect again by itself. Use Disconnect to keep it out.')}
                onClick={() => void run(async () => void (await api.del(`/api/security/sessions/${s.id}`)))}
              >
                {L('close')}
              </button>
            </li>
          ))}
        </ul>
      )}
      {d.kind === 'browser' ? (
        <div className="flex flex-wrap gap-x-5 gap-y-1">
          {DEVICE_PERMISSIONS.map((p) => (
            <label key={p.id} className="flex items-center gap-2 text-xs text-muted" title={L(p.hint)}>
              <input
                type="checkbox"
                className="accent-teal"
                disabled={busy}
                checked={d.permissions[p.id]}
                onChange={(e) => {
                  const on = e.target.checked
                  void run(async () => void (await api.put(`${url}/permissions`, { [p.id]: on })))
                }}
              />
              {L(p.label)}
            </label>
          ))}
        </div>
      ) : (
        <p className="text-xs text-subtle">{L('This app can only receive phone commands from KOCHERLA. It cannot open your conversations, notes or settings.')}</p>
      )}
    </li>
  )
}

function Small({ children, ...p }: { children: ReactNode; disabled: boolean; onClick: () => void }) {
  return (
    <button className="btn-ghost !px-3 !py-1 text-xs" {...p}>
      {children}
    </button>
  )
}

function PolicyBox({ o, busy, run }: { o: SecurityOverview; busy: boolean; run: Run }) {
  const L = useT()
  const p = o.policies
  const save = (patch: Partial<Policies>) => void run(async () => void (await api.put('/api/security/policies', patch)))
  const box = (key: 'show_alerts' | 'speak_alerts' | 'watch_sensors', label: string, hint: string) => (
    <label className="flex items-start gap-2 text-sm">
      <input type="checkbox" className="mt-1 accent-teal" disabled={busy} checked={p[key]} onChange={(e) => save({ [key]: e.target.checked })} />
      <span>
        <span className="text-fg">{label}</span>
        <span className="block text-xs text-muted">{hint}</span>
      </span>
    </label>
  )
  return (
    <Section title={L('Policies')}>
      <div className="space-y-3">
        {box('show_alerts', L('Show security alerts'), L('A card in the KOCHERLA window, on every page.'))}
        {box('speak_alerts', L('Say security alerts aloud'), L('Only while the assistant is open and nobody is talking to it.'))}
        {box(
          'watch_sensors',
          L('Tell me when a program uses the camera or microphone for the first time'),
          L('From Windows’ own list, the one in Settings → Privacy & security. Only the names of programs are read.'),
        )}
        <label className="flex flex-wrap items-center gap-2 text-sm text-fg">
          {L('Remove paired devices that are not used')}
          <select
            className="input !w-40 !py-1 text-xs"
            disabled={busy}
            value={p.remove_unused_days}
            onChange={(e) => save({ remove_unused_days: Number(e.target.value) })}
          >
            {o.unused_choices.map((n) => (
              <option key={n} value={n}>
                {n === 0 ? L('never') : L('for {n} days', { n })}
              </option>
            ))}
          </select>
        </label>
      </div>
    </Section>
  )
}
