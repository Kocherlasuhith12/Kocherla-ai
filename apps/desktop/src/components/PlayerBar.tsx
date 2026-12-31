import { useT } from '../lib/i18n'
import { useMedia } from '../lib/media'
import { clock } from '../lib/music'
import { Glass } from './Glass'
import { Transport } from './Transport'

/** Now playing: floats over the page while KOCHERLA's own music player is playing or paused. */
export function PlayerBar() {
  const L = useT()
  const { s, active, busy, err, control } = useMedia()
  if (!active || !s?.track) return null

  const t = s.track
  const dur = t.duration_s ?? 0
  const pct = dur ? Math.min(100, (s.position_s / dur) * 100) : 0
  const playing = s.state === 'playing'

  return (
    <Glass
      data-player
      className="fade-up fixed bottom-3 left-[88px] right-3 z-20 mx-auto flex h-[72px] max-w-[760px] items-center gap-3.5 rounded-[36px] pl-3 pr-3.5 md:left-[268px]"
      role="region"
      aria-label={L('Now playing')}
    >
      <span className={`grid size-12 shrink-0 place-items-center rounded-full bg-teal/15 text-teal ${playing ? '' : 'opacity-60'}`} aria-hidden>
        <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm12-2a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
        </svg>
      </span>
      <div className="min-w-0 flex-1">
        <p className="indic truncate text-sm font-semibold !leading-5 text-fg">{t.title}</p>
        <p className="indic truncate text-xs !leading-4 tabular-nums text-muted">
          {[t.artist, t.album].filter(Boolean).join(' · ') || L('Local music')} · {L('{i} of {n}', { i: s.index + 1, n: s.queue_length })} · {clock(s.position_s)}
          {dur > 0 && ` / ${clock(dur)}`}
        </p>
        {err ? (
          <p className="truncate text-xs text-kumkum">{err}</p>
        ) : (
          dur > 0 && (
            <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-contrast/15" aria-hidden>
              <div className="h-full rounded-full bg-fg transition-[width] duration-1000 ease-linear" style={{ width: `${pct}%` }} />
            </div>
          )
        )}
      </div>
      <Transport playing={playing} busy={busy} control={(a) => void control(a)} />
    </Glass>
  )
}
