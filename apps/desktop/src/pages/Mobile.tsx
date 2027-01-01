import { useEffect, useMemo, useState } from 'react'
import { api, type ToolResult } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import { Empty, ErrorText, Section, Stat } from '../components/ui'

interface PhoneInfo {
  model?: string
  manufacturer?: string
  android?: string
  battery?: number
  charging?: boolean
  network?: string
  screen_on?: boolean
  locked?: boolean
  secure?: boolean
  can_lock?: boolean
  can_side_lock?: boolean
  can_see_apps?: boolean
  can_wake?: boolean
  can_call?: boolean
  can_brightness?: boolean
  can_read_notifications?: boolean
  can_read_screen?: boolean
  can_reply?: boolean
  ringing?: boolean
}
interface Phone {
  id: string
  name: string
  connected: boolean
  since: number
  app_version: string
  info: PhoneInfo
  apps: number
}
interface HistoryItem {
  at: number
  action: string
  args: Record<string, unknown>
  status: string
  detail: string
  device: string
  ms: number | null
}
interface PhoneStatus {
  enabled: boolean
  phones: Phone[]
  history: HistoryItem[]
  apps: { label: string; package: string }[]
  reads_notes?: boolean
}
interface LanDevice {
  id: string
  name: string
  kind?: string
  paired_at: number
  last_seen: number
}
interface LanStatus {
  running: boolean
  devices: LanDevice[]
}

/** KOCHERLA Companion: the paired Android phone (backend/phone, apps/android). */
export function MobilePage() {
  const L = useT()
  const f = useFmt()
  const [st, setSt] = useState<PhoneStatus | null>(null)
  const [lan, setLan] = useState<LanStatus | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [pair, setPair] = useState<{ url: string; qr: string; until: number } | null>(null)
  const [filter, setFilter] = useState('')
  const load = async () => {
    const [p, l] = await Promise.all([api.get<PhoneStatus>('/api/phone/status'), api.get<LanStatus>('/api/lan/status')])
    setSt(p)
    setLan(l)
  }
  useEffect(() => {
    load().catch((e) => setErr(e.message))
    const id = setInterval(() => load().catch(() => {}), pair ? 2000 : 5000)
    return () => clearInterval(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pair])
  useEffect(() => {
    if (pair && st?.phones.some((p) => p.connected && p.since * 1000 > pair.until - 300000)) setPair(null)
  }, [st, pair])

  const run = async (fn: () => Promise<unknown>) => {
    setErr(null)
    setMsg(null)
    setBusy(true)
    try {
      await fn()
      await load()
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const command = (tool: string, args: Record<string, unknown> = {}) =>
    run(async () => {
      const r = await api.post<ToolResult>('/api/phone/command', { tool, args })
      if (r.status === 'error') throw new Error(r.error || L('The phone could not do that.'))
      setMsg(r.verification || L('Done.'))
    })

  const phone = st?.phones.find((p) => p.connected) ?? st?.phones[0]
  const info = phone?.info ?? {}
  const appsShown = useMemo(
    () => (st?.apps ?? []).filter((a) => a.label.toLowerCase().includes(filter.trim().toLowerCase())),
    [st, filter],
  )
  const androidDevices = (lan?.devices ?? []).filter((d) => d.kind === 'android_app')
  const left = pair ? Math.max(0, Math.round((pair.until - Date.now()) / 1000)) : 0

  if (!st) return <ErrorText error={err} />
  return (
    <div className="space-y-6">
      <Section
        title={L('Your phone')}
        subtitle={L('Control your Android phone from KOCHERLA over your home Wi-Fi, with the KOCHERLA Companion app. Unlocking uses Android’s own Smart Lock or face recognition; KOCHERLA never stores or types your PIN.')}
        action={
          <div className="flex flex-wrap gap-2">
            {st.enabled ? (
              <span className="chip border-teal/40 text-teal">{L('phone control on')}</span>
            ) : (
              <span className="chip">{L('phone control off')}</span>
            )}
            {phone?.connected ? (
              <span className="chip border-teal/40 text-teal">{L('connected')}</span>
            ) : (
              <span className="chip">{L('not connected')}</span>
            )}
          </div>
        }
      >
        {!phone ? (
          <Empty>{L('No phone yet. Pair the KOCHERLA Companion app below.')}</Empty>
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-fg">
              {phone.name}
              {info.android && <span className="text-muted"> · Android {info.android}</span>}
              {phone.app_version && <span className="text-muted"> · {L('app')} {phone.app_version}</span>}
              {!phone.connected && <span className="text-muted"> · {L('last seen')} {f.dateTime(phone.since)}</span>}
            </p>
            <div className="grid gap-3 sm:grid-cols-4">
              <Stat label={L('Battery')} value={typeof info.battery === 'number' && info.battery >= 0 ? `${info.battery}%` : '—'} hint={info.charging ? L('charging') : undefined} />
              <Stat label={L('Charging')} value={info.charging ? L('yes') : L('no')} />
              <Stat label={L('Network')} value={info.network ?? '—'} />
              <Stat label={L('Screen')} value={info.screen_on ? (info.locked ? L('on, locked') : L('on, unlocked')) : L('off')} />
            </div>
            <div className="flex flex-wrap gap-2">
              <button className="btn-ghost" disabled={busy || !phone.connected} onClick={() => void command('phone_wake')}>
                {L('Wake screen')}
              </button>
              <button className="btn-ghost" disabled={busy || !phone.connected} onClick={() => void command('phone_unlock')}>
                {L('Unlock')}
              </button>
              <button className="btn-ghost" disabled={busy || !phone.connected} onClick={() => void command('phone_lock')}>
                {L('Lock')}
              </button>
              <button
                className={info.ringing ? 'btn-primary' : 'btn-ghost'}
                disabled={busy || !phone.connected}
                onClick={() => void command(info.ringing ? 'phone_stop_ringing' : 'phone_find')}
              >
                {info.ringing ? L('Stop ringing') : L('Ring my phone')}
              </button>
              <button className="btn-ghost" disabled={busy || !phone.connected} onClick={() => void command('phone_status')}>
                {L('Refresh')}
              </button>
            </div>
            {phone.connected && (
              <ul className="indic space-y-1 text-sm">
                <li className={info.can_wake ? 'text-teal' : 'text-saffron'}>
                  {info.can_wake ? '✓ ' : '• '}
                  {L('Display over other apps (wake, unlock, open apps)')}
                  {!info.can_wake && ` — ${L('allow it in the Companion app')}`}
                </li>
                <li className={info.can_see_apps ? 'text-teal' : 'text-saffron'}>
                  {info.can_see_apps ? '✓ ' : '• '}
                  {L('Usage access (check which app is open, to close apps)')}
                  {!info.can_see_apps && ` — ${L('allow it in the Companion app')}`}
                </li>
                <li className={info.can_call ? 'text-teal' : 'text-saffron'}>
                  {info.can_call ? '✓ ' : '• '}
                  {L('Phone calls (call after you say yes, decline calls)')}
                  {!info.can_call && ` — ${L('allow it in the Companion app')}`}
                </li>
                <li className={info.can_brightness ? 'text-teal' : 'text-saffron'}>
                  {info.can_brightness ? '✓ ' : '• '}
                  {L('Modify system settings (brightness)')}
                  {!info.can_brightness && ` — ${L('allow it in the Companion app')}`}
                </li>
                {(['can_read_notifications', 'can_reply', 'can_read_screen'] as const).map((k) => (
                  <li key={k} className={info[k] ? 'text-teal' : 'text-saffron'}>
                    {info[k] ? '✓ ' : '• '}
                    {k === 'can_read_notifications'
                      ? L('Read notifications (new ones aloud, and when you ask)')
                      : k === 'can_reply'
                        ? L('Answer messages (“reply …”, sent only after you say yes)')
                        : L('Read the phone’s screen (only when you ask)')}
                    {!info[k] &&
                      ` — ${info[k] === undefined ? L('needs Companion {v} or newer on the phone', { v: k === 'can_reply' ? '0.8.0' : '0.7.0' }) : L('allow it in the Companion app')}`}
                  </li>
                ))}
                <li className={info.can_side_lock ? 'text-teal' : 'text-saffron'}>
                  {info.can_side_lock ? '✓ ' : '• '}
                  {L('Lock like the side key')}
                  {!info.can_side_lock &&
                    ` — ${
                      info.can_lock
                        ? L('off: “lock my phone” uses the admin lock, so the next unlock needs your PIN. Turn it on in the Companion app')
                        : L('allow it in the Companion app')
                    }`}
                </li>
              </ul>
            )}
            {phone.connected && info.can_read_notifications && (
              <div>
                <button
                  role="switch"
                  aria-checked={!!st.reads_notes}
                  disabled={busy}
                  onClick={() => void command('phone_read_notifications', { on: !st.reads_notes })}
                  className="flex min-h-11 items-center gap-2.5 rounded-full text-sm text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal"
                >
                  <span className="switch" />
                  {L('Read new notifications aloud')}
                </button>
                <p className="indic text-xs text-muted">
                  {L('On this computer only. When the phone is on vibrate, silent or Do Not Disturb they are shown, not spoken. One-time codes are hidden, and nothing that is read is saved.')}
                </p>
              </div>
            )}
            {msg && <p className="text-sm text-teal">{msg}</p>}
          </div>
        )}
        <div className="mt-4 flex flex-wrap gap-2 border-t border-line pt-4">
          {st.enabled ? (
            <button
              className="btn-danger"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  await api.post('/api/phone/disconnect')
                  setPair(null)
                  setMsg(L('Disconnected. Phone control is off until you turn it on again.'))
                })
              }
            >
              {L('Emergency disconnect')}
            </button>
          ) : (
            <button className="btn-primary" disabled={busy} onClick={() => void run(() => api.put('/api/phone/enabled', { enabled: true }))}>
              {L('Turn phone control on')}
            </button>
          )}
        </div>
        <ErrorText error={err} />
      </Section>

      <Section
        title={L('Pair the Android app')}
        subtitle={L('Install the KOCHERLA Companion app on your phone, then scan this QR code with it. The code works once, for 5 minutes.')}
      >
        {!lan?.running ? (
          <p className="indic text-sm text-saffron">{L('Turn on “iPad & phone” in Settings first: the phone connects through it.')}</p>
        ) : (
          <div className="space-y-3">
            <button
              className="btn-primary"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  const r = await api.post<{ url: string; qr: string; expires_in: number }>('/api/lan/pair?kind=app')
                  setPair({ url: r.url, qr: r.qr, until: Date.now() + r.expires_in * 1000 })
                })
              }
            >
              {L('Show pairing QR code')}
            </button>
            {pair && (
              <div className="flex flex-wrap items-start gap-4 rounded-xl border border-line bg-contrast/[0.02] p-3">
                <img src={pair.qr} alt={L('Pairing QR code')} className="h-48 w-48 rounded-lg" />
                <div className="indic max-w-sm space-y-1 text-sm text-muted">
                  <p className="text-fg">{L('In the Companion app, tap “Scan the PC’s QR code”, then Pair.')}</p>
                  <p>{L('Expires in {s} s.', { s: left })}</p>
                </div>
              </div>
            )}
          </div>
        )}
        {androidDevices.length > 0 && (
          <ul className="mt-4 space-y-2">
            {androidDevices.map((d) => (
              <li key={d.id} className="flex items-center justify-between gap-3 rounded-xl border border-line px-3 py-2 text-sm">
                <span>
                  {d.name} <span className="text-muted">· {L('paired')} {f.dateTime(d.paired_at)}</span>
                </span>
                <button
                  className="btn-ghost"
                  onClick={() => {
                    if (confirm(L('Remove {n}? It is disconnected at once and must be paired again.', { n: d.name })))
                      void run(() => api.del(`/api/lan/devices/${d.id}`))
                  }}
                >
                  {L('Remove')}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title={L('Apps on your phone')} subtitle={L('Say “open Instagram on my phone”, or open one here.')}>
        {(st.apps ?? []).length === 0 ? (
          <Empty>{L('The app list appears when the phone is connected.')}</Empty>
        ) : (
          <>
            <input className="input mb-3" placeholder={L('Search apps')} value={filter} onChange={(e) => setFilter(e.target.value)} aria-label={L('Search apps')} />
            <div className="grid max-h-80 gap-2 overflow-y-auto sm:grid-cols-3">
              {appsShown.map((a) => (
                <button key={a.package} className="btn-ghost justify-start truncate text-left" title={a.package} disabled={busy || !phone?.connected} onClick={() => void command('phone_open_app', { app: a.label })}>
                  {a.label}
                </button>
              ))}
            </div>
          </>
        )}
      </Section>

      <Section title={L('Command history')} subtitle={L('What KOCHERLA asked the phone to do (this session). The full record is in the audit log.')}>
        {st.history.length === 0 ? (
          <Empty>{L('Nothing yet.')}</Empty>
        ) : (
          <ul className="space-y-1 text-sm">
            {st.history.slice(0, 20).map((h, i) => (
              <li key={i} className="flex flex-wrap gap-x-3 text-muted">
                <span className="tabular-nums">{f.dateTime(h.at)}</span>
                <span className="text-fg">{h.action}</span>
                <span className={h.status === 'ok' ? 'text-teal' : 'text-saffron'}>{h.status}</span>
                {h.detail && <span>{h.detail}</span>}
                {h.ms != null && <span className="tabular-nums">{h.ms} ms</span>}
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  )
}
