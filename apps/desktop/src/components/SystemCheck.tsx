import type { ReactNode } from 'react'
import { useT } from '../lib/i18n'
import { appsLeft, checkText, howLong, sizeText, type AppRow, type CheckItem, type Report } from '../lib/checkup'

// The system check ("check the system"), on the voice card and in Settings > System Resources.

/** Waiting, in order, or a problem. */
function Mark({ state, size = 20 }: { state: CheckItem['state'] | 'wait'; size?: number }) {
  const box = { width: size, height: size }
  if (state === 'bad')
    return (
      <span aria-hidden style={box} className="grid shrink-0 place-items-center rounded-full bg-fg text-[13px] font-extrabold leading-none text-canvas">
        !
      </span>
    )
  if (state === 'wait') return <span aria-hidden style={box} className="shrink-0 rounded-full border-[1.5px] border-dashed border-contrast/35" />
  return (
    <span aria-hidden style={box} className="grid shrink-0 place-items-center rounded-full border border-contrast/25">
      {state === 'ok' ? (
        <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M5 12.5l4.5 4.5L19 7.5" />
        </svg>
      ) : (
        <span className="h-[1.5px] w-2 rounded-full bg-muted" />
      )}
    </span>
  )
}

/** Small to look at, 44 px to hit. */
function Button({ main, big, children, ...rest }: { main?: boolean; big?: boolean; children: ReactNode } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type="button"
      {...rest}
      className={`ring-focus relative whitespace-nowrap rounded-full px-4 text-[13.5px] font-semibold transition active:scale-[0.97] disabled:cursor-default disabled:opacity-40 before:absolute before:inset-x-0 ${big ? 'h-10 before:-inset-y-0.5' : 'h-[34px] before:-inset-y-[5px]'} ${main ? 'bg-fg text-canvas hover:opacity-90' : 'border border-contrast/20 text-fg hover:bg-contrast/[0.07]'}`}
    >
      {children}
    </button>
  )
}

/** Every check; the memory has a bar. On the card the others stand in two columns. */
export function Checks({ report, columns = 1, only }: { report: Report; columns?: 1 | 2; only?: 'memory' }) {
  const L = useT()
  const NAMES: Record<string, string> = {
    memory: L('Memory'),
    processor: L('Processor'),
    disk: L('Disk'),
    battery: L('Battery'),
    internet: L('Internet'),
    security: L('Windows security'),
    microphone: L('Microphone'),
    ai: L('AI model'),
    phone: L('Phone'),
  }
  const ids = report.done ? report.checks.map((c) => c.id) : report.order
  const of = (id: string) => report.checks.find((c) => c.id === id)
  const memory = of('memory')
  return (
    <div role="group" aria-label={L('System check')}>
      <div className="flex min-h-[34px] items-center gap-2.5">
        <Mark state={memory?.state ?? 'wait'} />
        <span className="text-sm font-semibold">{NAMES.memory}</span>
        <span aria-hidden className="mx-2 h-2 flex-1 overflow-hidden rounded-full bg-contrast/[0.12]">
          <span className="block h-full rounded-full bg-fg transition-[width] duration-500" style={{ width: `${memory?.n ?? 0}%` }} />
        </span>
        <span className="whitespace-nowrap text-[13.5px] font-semibold tabular-nums">
          {!memory ? '…' : report.was != null && memory.n != null ? L('{n}%, was {was}%', { n: memory.n, was: report.was }) : checkText(memory, L)}
        </span>
      </div>
      {only !== 'memory' && (
        <ul className={columns === 2 ? 'grid grid-cols-2 gap-x-[30px]' : ''}>
          {ids
            .filter((id) => id !== 'memory')
            .map((id) => {
              const c = of(id)
              return (
                <li key={id} className="flex min-h-[34px] min-w-0 items-center gap-2.5">
                  <Mark state={c?.state ?? 'wait'} />
                  <span className="whitespace-nowrap text-sm">{NAMES[id] ?? id}</span>
                  <span className={`ml-auto min-w-0 truncate text-[13.5px] tabular-nums ${c?.state === 'bad' ? 'font-semibold' : 'text-muted'}`}>{c ? checkText(c, L) : '…'}</span>
                </li>
              )
            })}
        </ul>
      )}
    </div>
  )
}

interface Acts {
  close: (names: string[]) => void
  end: (name: string) => void
  keep?: () => void
  busy?: boolean
  ending?: string | null // it is asked beside this app whether to end it
  ask?: (name: string | null) => void // without it, `end` is asked elsewhere
}

/** The open apps that are not being used, and what became of them. */
export function UnusedApps({ report, acts, card }: { report: Report; acts: Acts; card?: boolean }) {
  const L = useT()
  const { apps } = report
  const left = appsLeft(report)
  const touched = apps.some((a) => a.now)
  const say = left.map((a) => a.name.replace(/^Microsoft /, '')).find((n) => n.length <= 14) // short enough to say, and for the line
  const line = (a: AppRow) =>
    acts.ending === a.name
      ? L('Unsaved work in it will be lost.')
      : a.now === 'closed'
        ? L('Closed')
        : a.now === 'asking'
          ? L('Still open. It may be asking to save your work')
          : a.now === 'background'
            ? L('Still running in the background')
            : a.now === 'in_use'
              ? L('Left open, because you are using it')
              : a.now === 'not_ended'
                ? L('Windows did not let it be ended')
                : howLong(a, L)
  return (
    <div>
      <div className="mb-1.5 flex min-h-[26px] items-baseline justify-between gap-4">
        <h3 className="text-sm font-bold">{touched ? L('Apps') : L('Open, but you aren’t using them')}</h3>
        {!touched && apps.length > 1 && <span className="text-[13px] tabular-nums text-muted">{sizeText(apps.reduce((n, a) => n + a.mb, 0))}</span>}
      </div>
      <ul className={card ? 'max-h-[236px] overflow-y-auto' : ''}>
        {apps.map((a) => (
          <li key={a.name} className="flex min-h-[54px] items-center gap-3 border-t border-line">
            <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-[9px] bg-contrast/[0.09] text-sm font-bold">
              {a.name.replace(/^Microsoft /, '')[0]}
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[14.5px] font-semibold leading-[1.3]">{a.name}</span>
              <span className="block text-[12.5px] leading-[1.35] text-muted">{line(a)}</span>
            </span>
            {acts.ending !== a.name && (
              <span className="whitespace-nowrap text-[13.5px] tabular-nums text-muted">{a.now === 'closed' ? L('{size} freed', { size: sizeText(a.mb) }) : sizeText(a.mb)}</span>
            )}
            {a.now === 'closed' ? (
              <Mark state="ok" size={22} />
            ) : acts.ending === a.name ? (
              <>
                <Button main disabled={acts.busy} onClick={() => acts.end(a.name)}>
                  {L('End it')}
                </Button>
                <Button onClick={() => acts.ask?.(null)}>{L('Keep it')}</Button>
              </>
            ) : a.now === 'asking' || a.now === 'background' ? (
              <Button disabled={acts.busy} onClick={() => (acts.ask ? acts.ask(a.name) : acts.end(a.name))} aria-label={L('End task: {app}', { app: a.name })}>
                {L('End task')}
              </Button>
            ) : a.now === 'not_ended' ? null : (
              <Button disabled={acts.busy} onClick={() => acts.close([a.name])} aria-label={L('Close {app}', { app: a.name })}>
                {L('Close')}
              </Button>
            )}
          </li>
        ))}
      </ul>
      {left.length > 1 && (
        <div className="mt-2.5 flex items-center gap-2.5">
          <Button main big disabled={acts.busy} onClick={() => acts.close(left.map((a) => a.name))}>
            {L('Close all {n}', { n: left.length })}
          </Button>
          {card && (
            <Button big disabled={acts.busy} onClick={acts.keep}>
              {L('Keep them')}
            </Button>
          )}
          <span className={`text-[13px] text-muted ${card ? 'ml-auto' : ''}`}>
            {card ? say && L('or say “close {app}”', { app: say }) : L('An app with unsaved work can still ask you to save it.')}
          </span>
        </div>
      )}
    </div>
  )
}
