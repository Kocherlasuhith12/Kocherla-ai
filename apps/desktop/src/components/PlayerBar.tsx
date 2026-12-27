import { useEffect, useState } from 'react'
import { api, runTool, type MediaStatus } from '../lib/api'
import { useT } from '../lib/i18n'

/** Now playing: shown while KOCHERLA's own music player is playing or paused. */
export function PlayerBar() {
  const L = useT()
  const [s, setS] = useState<MediaStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const active = s?.state === 'playing' || s?.state === 'paused'
  useEffect(() => {
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    const poll = async () => {
      let on = false
      try {
        const st = await api.get<MediaStatus>('/api/media/status')
        on = st.state === 'playing' || st.state === 'paused'
        if (!stopped) setS(st)
      } catch {
        /* the service is restarting */
      }
      // fast while music is on (progress bar), slower otherwise (music started by voice still shows up)
      if (!stopped) timer = setTimeout(poll, on ? 1000 : 3000)
    }
    void poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [])

  if (!active || !s?.track) return null

  const control = async (action: string) => {
    setBusy(true)
    setErr(null)
    try {
      const r = await runTool('media_control', { action })
      if (r.status === 'error') setErr(r.error ?? L('That did not work.'))
      setS(await api.get<MediaStatus>('/api/media/status'))
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  const t = s.track
  const dur = t.duration_s ?? 0
  const pct = dur ? Math.min(100, (s.position_s / dur) * 100) : 0
  const playing = s.state === 'playing'

  return (
    <div className="relative shrink-0 border-t border-line bg-surface/90 backdrop-blur" role="region" aria-label={L('Now playing')}>
      {dur > 0 && (
        <div className="absolute inset-x-0 top-0 h-0.5 bg-contrast/10" aria-hidden>
          <div className="h-full bg-teal transition-[width] duration-1000 ease-linear" style={{ width: `${pct}%` }} />
        </div>
      )}
      <div className="flex items-center gap-3 px-4 py-2.5">
        <span className={`grid size-9 shrink-0 place-items-center rounded-lg bg-teal/15 text-teal ${playing ? '' : 'opacity-60'}`} aria-hidden>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
            <path d="M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm12-2a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
          </svg>
        </span>
        <div className="min-w-0 flex-1">
          <p className="indic truncate text-sm font-medium text-fg">{t.title}</p>
          <p className="indic truncate text-xs text-muted">
            {[t.artist, t.album].filter(Boolean).join(' · ') || L('Local music')}
            <span className="text-subtle">
              {' '}
              · {L('{i} of {n}', { i: s.index + 1, n: s.queue_length })} · {clock(s.position_s)}
              {dur > 0 && ` / ${clock(dur)}`}
            </span>
          </p>
          {err && <p className="text-xs text-kumkum">{err}</p>}
        </div>
        <div className="flex shrink-0 items-center gap-1">
          <IconBtn label={L('Previous')} disabled={busy} onClick={() => control('previous')} d="M19 20 9 12l10-8v16ZM5 19V5" />
          <button
            className="btn-primary !size-10 !p-0"
            disabled={busy}
            onClick={() => control(playing ? 'pause' : 'resume')}
            aria-label={playing ? L('Pause') : L('Resume')}
            title={playing ? L('Pause') : L('Resume')}
          >
            <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
              {playing ? <path d="M6 4h4v16H6zM14 4h4v16h-4z" /> : <path d="M7 4v16l13-8L7 4Z" />}
            </svg>
          </button>
          <IconBtn label={L('Next')} disabled={busy} onClick={() => control('next')} d="m5 4 10 8-10 8V4ZM19 5v14" />
          <IconBtn label={L('Stop')} disabled={busy} onClick={() => control('stop')} d="M6 6h12v12H6z" />
        </div>
      </div>
    </div>
  )
}

function IconBtn({ label, d, onClick, disabled }: { label: string; d: string; onClick: () => void; disabled?: boolean }) {
  return (
    <button className="btn-ghost !size-9 !p-0" onClick={onClick} disabled={disabled} aria-label={label} title={label}>
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d={d} />
      </svg>
    </button>
  )
}

function clock(s: number) {
  const m = Math.floor(s / 60)
  return `${m}:${String(Math.floor(s % 60)).padStart(2, '0')}`
}
