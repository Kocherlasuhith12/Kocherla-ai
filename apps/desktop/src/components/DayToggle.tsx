import type { KeyboardEvent } from 'react'
import type { DayPart } from '../lib/daytime'
import { useT } from '../lib/i18n'
import { click } from '../lib/sfx'

const PLACES: { part: DayPart; label: string }[] = [
  { part: 'night', label: 'Night' },
  { part: 'evening', label: 'Evening' },
  { part: 'morning', label: 'Morning' },
]

/**
 * Night, evening and morning, from left to right: the knob stands where the clock says, and goes where
 * you click. Its look is in index.css (.day-toggle); everything scales with --h, its height.
 */
export function DayToggle({ part, onChange }: { part: DayPart; onChange: (part: DayPart) => void }) {
  const L = useT()
  const go = (to: DayPart) => {
    if (to !== part) click()
    onChange(to)
  }
  const keys = (e: KeyboardEvent<HTMLDivElement>) => {
    const step = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -1 : 0
    if (!step) return
    e.preventDefault()
    const i = Math.min(2, Math.max(0, PLACES.findIndex((p) => p.part === part) + step))
    go(PLACES[i].part)
    e.currentTarget.querySelectorAll<HTMLElement>('[role="radio"]')[i].focus()
  }
  return (
    <div className="day-toggle" data-part={part} role="radiogroup" aria-label={L('Time of day')} onKeyDown={keys}>
      {PLACES.map((p) => (
        <span key={p.part} className={`day-body day-${p.part}`} aria-hidden />
      ))}
      <span className="day-knob" aria-hidden>
        {PLACES.map((p) => (
          <span key={p.part} className={`day-face day-${p.part}`}>
            <svg viewBox="-11.42 -11.42 22.84 22.84">{ICONS[p.part]}</svg>
          </span>
        ))}
      </span>
      {PLACES.map((p) => (
        <button key={p.part} type="button" role="radio" aria-checked={p.part === part} aria-label={L(p.label)} title={L(p.label)} tabIndex={p.part === part ? 0 : -1} onClick={() => go(p.part)} />
      ))}
    </div>
  )
}

/** Dots of the pictures: x and y of the centre, and the size, in steps of the dot grid. */
type Dot = [x: number, y: number, size: number, dim?: number]
const row = (y: number, from: number, to: number, size: number): Dot[] => Array.from({ length: to - from + 1 }, (_, i) => [from + i, y, size])
const both = (dots: Dot[]): Dot[] => dots.flatMap(([x, y, s]): Dot[] => [[x, y, s], [-x, y, s]])

const SUN: Dot[] = [
  ...[-1, 0, 1].flatMap((y) => row(y, -1, 1, 0.87)),
  ...([[3, 0.83], [4, 0.83], [5, 0.67]] as const).flatMap(([d, s]): Dot[] => [[d, 0, s], [-d, 0, s], [0, d, s], [0, -d, s]]),
  ...([[3, 0.83], [4, 0.67]] as const).flatMap(([d, s]): Dot[] => [[d, d, s], [-d, d, s], [d, -d, s], [-d, -d, s]]),
]
const SUNSET: Dot[] = [
  ...row(-1, -2, 2, 0.87), ...row(0, -3, 3, 0.87), ...row(1, -4, 4, 0.87), ...row(2, -4, 4, 0.87),
  [0, -4.2, 0.55], [0, -3.08, 0.67],
  ...both([[3.47, -3.27, 0.55], [2.9, -2.3, 0.63], [5.97, -0.75, 0.55], [5, -0.2, 0.67]]),
  ...row(3.42, -6, 6, 0.6), // the horizon, and the sun in the water
  [-2, 4.5, 0.52], [-1, 4.5, 0.52], [0, 4.5, 0.42, 0.35], [1, 4.5, 0.42, 0.3], [2, 4.5, 0.52], [3, 4.5, 0.5],
  [-2, 5.49, 0.42], [-1, 5.49, 0.42], [0, 5.49, 0.38, 0.35], [1, 5.49, 0.38, 0.3], [2, 5.49, 0.42],
  [-1, 6.4, 0.38, 0.8], [0, 6.4, 0.36, 0.3], [1, 6.4, 0.36, 0.3],
]
const MOON: Dot[] = [
  ...row(-4, -3, -2, 0.76), ...row(-3, -4, -2, 0.76), ...row(-2, -5, -3, 0.76), ...row(-1, -5, -3, 0.76), ...row(0, -5, -2, 0.76),
  ...row(1, -5, -2, 0.76), ...row(2, -5, -1, 0.76), ...row(3, -5, 4, 0.76), ...row(4, -4, 3, 0.76), ...row(5, -3, 2, 0.76),
  [4, -4, 0.8], [3, -4, 0.62], [5, -4, 0.62], [4, -5, 0.62], [4, -3, 0.62], [4, -6, 0.46], [6, -4, 0.42, 0.85], [2, -4, 0.4, 0.6], [4, -2, 0.42, 0.7],
  [6, 0, 0.5],
]
const draw = (dots: Dot[]) => dots.map(([x, y, s, dim], i) => <rect key={i} x={x - s / 2} y={y - s / 2} width={s} height={s} rx={s * 0.28} opacity={dim} />)
const ICONS: Record<DayPart, ReturnType<typeof draw>> = { night: draw(MOON), evening: draw(SUNSET), morning: draw(SUN) }
