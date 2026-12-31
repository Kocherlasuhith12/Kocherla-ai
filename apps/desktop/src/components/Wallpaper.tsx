import { memo } from 'react'

// The picture behind the glass: the voice ring's waves, unrolled into ribbons. It is still on
// purpose. The graphics chip also runs the AI model, and a moving picture would make every
// glass surface redraw all the time.

interface Wave { y: number; l1: number; p1: number; h1: number; l2: number; p2: number; h2: number }

/** `n` lines, each one a step on the way from wave a to wave b. */
function ribbon(n: number, a: Wave, b: Wave): string {
  let d = ''
  for (let i = 0; i < n; i++) {
    const m = (k: keyof Wave) => a[k] + ((b[k] - a[k]) * i) / (n - 1)
    for (let x = -40; x <= 1640; x += 24) {
      const y = m('y') + Math.sin(x / m('l1') + m('p1')) * m('h1') + Math.sin(x / m('l2') + m('p2')) * m('h2')
      d += `${x === -40 ? 'M' : 'L'}${x} ${y.toFixed(1)}`
    }
  }
  return d
}
const LOWER = ribbon(40, { y: 640, l1: 330, p1: 0.4, h1: 120, l2: 170, p2: 0, h2: 34 }, { y: 860, l1: 280, p1: 1.5, h1: 190, l2: 210, p2: 1.4, h2: 60 })
const UPPER = ribbon(34, { y: 150, l1: 360, p1: 2.4, h1: 110, l2: 190, p2: 1, h2: 30 }, { y: 330, l1: 300, p1: 3.6, h1: 170, l2: 240, p2: 2.6, h2: 50 })

const LOOK = {
  dark: {
    base: '#04050a',
    glows: [[120, 820, 420, 260, '#0c8f86', 0.62], [300, 120, 380, 200, '#3b3fc4', 0.55], [1180, 240, 420, 220, '#4a2fb0', 0.42], [1500, 860, 420, 240, '#c2470f', 0.46], [820, 760, 420, 170, '#1546a8', 0.38]],
    lower: ['#2dd4bf', '#7c83ff', '#ff8a3d'],
    upper: ['#7c83ff', '#38bdf8', '#c084fc'],
    strength: [0.34, 0.26],
  },
  light: {
    base: '#e9ecf4',
    glows: [[120, 820, 420, 280, '#7fe3d6', 0.85], [300, 120, 400, 220, '#b0b6ff', 0.95], [1180, 220, 440, 240, '#d9c4ff', 0.9], [1500, 860, 440, 260, '#ffc59c', 0.95], [820, 780, 420, 190, '#a9d3ff', 0.85]],
    lower: ['#0d9488', '#5157e8', '#ea580c'],
    upper: ['#5157e8', '#0284c7', '#9333ea'],
    strength: [0.3, 0.22],
  },
} as const

export const Wallpaper = memo(function Wallpaper({ theme }: { theme: 'dark' | 'light' }) {
  const w = LOOK[theme]
  const stops = (c: readonly string[], middle: number) => c.map((x, i) => <stop key={x} offset={[0, middle, 1][i]} stopColor={x} />)
  return (
    <svg viewBox="0 0 1600 1000" preserveAspectRatio="xMidYMid slice" className="pointer-events-none absolute inset-0 size-full" style={{ willChange: 'transform' }} aria-hidden>
      <defs>
        <filter id="wall-soft" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="90" />
        </filter>
        <linearGradient id="wall-lower">{stops(w.lower, 0.45)}</linearGradient>
        <linearGradient id="wall-upper">{stops(w.upper, 0.55)}</linearGradient>
      </defs>
      <rect width="1600" height="1000" fill={w.base} />
      <g filter="url(#wall-soft)">
        {w.glows.map(([cx, cy, rx, ry, fill, opacity]) => (
          <ellipse key={fill} {...{ cx, cy, rx, ry, fill, opacity }} />
        ))}
      </g>
      <path d={LOWER} fill="none" stroke="url(#wall-lower)" strokeWidth="1.1" opacity={w.strength[0]} />
      <path d={UPPER} fill="none" stroke="url(#wall-upper)" opacity={w.strength[1]} />
    </svg>
  )
})
