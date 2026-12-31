import { useT } from '../lib/i18n'

/** Previous, pause or resume, next and stop for KOCHERLA's own player. */
export function Transport({ playing, busy, control }: { playing: boolean; busy: boolean; control: (action: string) => void }) {
  const L = useT()
  const main = playing ? L('Pause') : L('Resume')
  return (
    <div className="flex shrink-0 items-center gap-1">
      <Round label={L('Previous')} disabled={busy} onClick={() => control('previous')} d="M19 20 9 12l10-8v16ZM5 19V5" />
      <button className="btn-primary !size-11 !p-0" disabled={busy} onClick={() => control(playing ? 'pause' : 'resume')} aria-label={main} title={main}>
        <svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
          {playing ? <path d="M6 4h4v16H6zM14 4h4v16h-4z" /> : <path d="M7 4v16l13-8L7 4Z" />}
        </svg>
      </button>
      <Round label={L('Next')} disabled={busy} onClick={() => control('next')} d="m5 4 10 8-10 8V4ZM19 5v14" />
      <Round label={L('Stop')} disabled={busy} onClick={() => control('stop')} d="M6 6h12v12H6z" />
    </div>
  )
}

function Round({ label, d, onClick, disabled }: { label: string; d: string; onClick: () => void; disabled?: boolean }) {
  return (
    <button className="btn !size-10 !p-0 hover:bg-contrast/[0.08] active:scale-95" onClick={onClick} disabled={disabled} aria-label={label} title={label}>
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d={d} />
      </svg>
    </button>
  )
}
