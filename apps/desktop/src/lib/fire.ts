// The overlay's light: the fire orb with its ring, and the wave beside it, drawn on empty canvases. No React here.

export type Mood = 'idle' | 'listening' | 'thinking' | 'speaking'

/** t and spin run on; the others ease between 0 and 1. */
export interface Fire {
  t: number
  spin: number
  level: number // loudness of the voice
  open: number // the strands of light part: there is a voice to follow
  think: number // one light runs round the ring and along the wave
  swell: number // the orb grows with the voice: it is KOCHERLA's own
  pace: number // 0: everything stands still
}

export const newFire = (): Fire => ({ t: 0, spin: 0, level: 0, open: 0, think: 0, swell: 0, pace: 0 })

/**
 * Moves the light on by `dt` seconds. It follows a voice and the thinking in any case; while KOCHERLA only
 * waits it drifts slowly, or with Windows' animations off (`calm`) comes to rest. False: nothing moved, so
 * nothing has to be drawn.
 */
export function advance(f: Fire, dt: number, mood: Mood, level: number, calm: boolean): boolean {
  const voice = mood === 'listening' || mood === 'speaking'
  const ease = (part: 'level' | 'open' | 'think' | 'swell' | 'pace', to: number, speed: number) => {
    const was = f[part]
    const next = was + (to - was) * Math.min(1, dt * speed)
    f[part] = Math.abs(to - next) < 0.004 ? to : next
    return f[part] !== was
  }
  const eased = [
    ease('level', voice ? Math.min(1, Math.max(0, level)) : 0, 16),
    ease('open', voice ? 1 : 0, 5),
    ease('think', mood === 'thinking' ? 1 : 0, 5),
    ease('swell', mood === 'speaking' ? 1 : 0, 5),
    ease('pace', calm && mood === 'idle' ? 0 : 1, 3),
  ]
  f.t += dt * f.pace
  f.spin += dt * f.pace * (0.7 + 4.6 * f.think + 1.2 * f.open)
  return f.pace > 0 || eased.includes(true)
}

const TAU = Math.PI * 2
const FIRE = { cream: '255,232,196', amber: '255,177,92', orange: '255,122,26', red: '225,29,42', wine: '122,14,22' }
type Hue = keyof typeof FIRE
const hue = (k: Hue, a = 1) => `rgba(${FIRE[k]},${a})`

/** An orb of radius `orb` inside a ring of radius `ring`, in the middle of a square of `size` CSS px. */
export function drawOrb(g: CanvasRenderingContext2D, size: number, orb: number, ring: number, f: Fire) {
  const { t, level, open, think } = f
  const m = size / 2
  const lit = Math.min(1, 0.62 + 0.5 * level + 0.25 * think)
  const r = orb * (1 + 0.02 * Math.sin(t * 1.6) + 0.16 * f.swell * level)
  const R = ring * (1 + 0.07 * level)

  // the light that falls from the orb on the ring
  const glow = g.createRadialGradient(m, m, r * 0.8, m, m, R * 1.32)
  glow.addColorStop(0, hue('orange', 0.42 * lit))
  glow.addColorStop(0.45, hue('red', 0.13 * lit))
  glow.addColorStop(1, hue('red', 0))
  g.fillStyle = glow
  g.beginPath()
  g.arc(m, m, R * 1.32, 0, TAU)
  g.fill()

  // the ring: three strands that lie on each other at rest, and part and bend with the voice
  const bend = R * (0.012 + 0.16 * open * level)
  const part = R * (0.012 + 0.05 * open)
  const strand = (i: number) => {
    g.beginPath()
    for (let k = 0; k < 96; k++) {
      const a = (k / 96) * TAU
      const wave = Math.sin(2 * a + t * 1.9 + i * 0.75) * 0.6 + Math.sin(3 * a - t * 2.6 + i * 1.25) * 0.45 + Math.sin(5 * a + t * 3.1 - i) * 0.16 * open
      const q = R + i * part * Math.sin(a + t * 0.7 + i) + bend * wave
      g.lineTo(m + Math.cos(a) * q, m + Math.sin(a) * q)
    }
    g.closePath()
    g.stroke()
  }
  const rest = 1 - think // while it thinks, one light runs round and the rest is dark behind it
  const colours = (a: number) => {
    const c = g.createConicGradient(f.spin, m, m)
    c.addColorStop(0, hue('cream', a))
    c.addColorStop(0.05, hue('amber', a))
    c.addColorStop(0.17, hue('orange', a * (0.35 + 0.65 * rest)))
    c.addColorStop(0.36, hue('red', a * (0.14 + 0.86 * rest)))
    c.addColorStop(0.5, hue('wine', a * (0.25 + 0.75 * rest)))
    c.addColorStop(0.62, hue('amber', a * 0.85 * rest))
    c.addColorStop(0.76, hue('red', a * (0.3 + 0.7 * rest)))
    c.addColorStop(0.92, hue('orange', a))
    c.addColorStop(1, hue('cream', a))
    return c
  }
  const width = Math.max(1.1, R * 0.075)
  g.save()
  g.globalCompositeOperation = 'lighter'
  g.lineJoin = 'round'
  g.filter = `blur(${(R * 0.16).toFixed(2)}px)`
  g.strokeStyle = colours(0.75 * lit)
  g.lineWidth = width * 2.6
  strand(0)
  g.filter = 'none'
  g.strokeStyle = colours(0.34 + 0.3 * open)
  g.lineWidth = width * 0.6
  strand(-1)
  strand(1)
  g.strokeStyle = colours(0.95)
  g.lineWidth = width
  strand(0)
  g.restore()

  // the orb: a ball of fire, lit from the upper left, with two lights that wander in it
  g.save()
  g.beginPath()
  g.arc(m, m, r, 0, TAU)
  g.clip()
  const fill = (style: CanvasGradient) => {
    g.fillStyle = style
    g.fillRect(m - r, m - r, r * 2, r * 2)
  }
  const ball = g.createRadialGradient(m - r * 0.3, m - r * 0.36, 0, m, m, r * 1.06)
  ball.addColorStop(0, '#fff0d8')
  ball.addColorStop(0.2, '#ffc27a')
  ball.addColorStop(0.48, '#ff7f22')
  ball.addColorStop(0.78, '#c9231f')
  ball.addColorStop(1, '#4a070c')
  fill(ball)
  const light = (x: number, y: number, q: number, k: Hue, a: number) => {
    const c = g.createRadialGradient(m + x * r, m + y * r, 0, m + x * r, m + y * r, q * r)
    c.addColorStop(0, hue(k, a))
    c.addColorStop(1, hue(k, 0))
    fill(c)
  }
  light(0.5 * Math.cos(t), 0.45 * Math.sin(t * 1.2), 0.8, 'red', 0.5)
  g.globalCompositeOperation = 'lighter'
  light(0.42 * Math.cos(t * 0.8 + 2.4), 0.42 * Math.sin(t + 1), 0.62, 'amber', 0.5 + 0.3 * level)
  g.globalCompositeOperation = 'source-over'
  const shade = g.createRadialGradient(m, m, r * 0.72, m, m, r)
  shade.addColorStop(0, 'rgba(50,4,8,0)')
  shade.addColorStop(1, 'rgba(50,4,8,0.62)')
  fill(shade)
  g.restore()

  // light on its lower right edge, and a shine at the upper left
  g.save()
  g.filter = `blur(${(r * 0.09).toFixed(2)}px)`
  g.lineWidth = r * 0.13
  g.lineCap = 'round'
  g.strokeStyle = hue('amber', 0.42)
  g.beginPath()
  g.arc(m, m, r * 0.88, 0.02 * Math.PI, 0.5 * Math.PI)
  g.stroke()
  g.fillStyle = 'rgba(255,255,255,0.7)'
  g.beginPath()
  g.ellipse(m - r * 0.36, m - r * 0.44, r * 0.24, r * 0.13, -0.7, 0, TAU)
  g.fill()
  g.restore()
}

// colour, waves across, speed, height, start
const STRANDS: [Hue, number, number, number, number][] = [
  ['wine', 1.4, 2.1, 0.95, 2.6],
  ['red', 1.9, 3.0, 1, 1.5],
  ['orange', 2.4, 4.0, 0.92, 0],
  ['amber', 2.9, 4.9, 0.66, 0.9],
  ['cream', 2.4, 4.0, 0.5, 0.5],
]

/** Strands of light that lie flat at rest and roll with the voice. */
export function drawWave(g: CanvasRenderingContext2D, w: number, h: number, f: Fire) {
  const { t, think } = f
  const mid = h / 2
  const high = mid * Math.min(0.96, 0.1 + 2 * f.level + 0.55 * think)
  const lit = Math.min(1, 0.3 + 0.7 * f.open + 0.3 * think)
  const at = 0.5 + 0.36 * Math.sin(t * 2.4) // while it thinks, one wave runs to and fro
  g.save()
  g.globalCompositeOperation = 'lighter'
  for (const [k, waves, speed, tall, start] of STRANDS) {
    const line = () => {
      g.beginPath()
      for (let x = 0; x <= w; x += 1.5) {
        const u = x / w
        const alone = 1 - think + think * 1.6 * Math.exp(-(((u - at) / 0.16) ** 2))
        g.lineTo(x, mid + high * tall * alone * Math.sin(Math.PI * u) ** 1.7 * Math.sin(u * TAU * waves - t * speed + start))
      }
      g.stroke()
    }
    const c = g.createLinearGradient(0, 0, w, 0)
    c.addColorStop(0, hue(k, 0))
    c.addColorStop(0.2, hue(k, 0.85 * lit))
    c.addColorStop(0.8, hue(k, 0.85 * lit))
    c.addColorStop(1, hue(k, 0))
    g.strokeStyle = c
    g.filter = 'blur(2.5px)'
    g.lineWidth = 2.6
    line()
    g.filter = 'none'
    g.lineWidth = k === 'cream' ? 1.1 : 1.5
    line()
  }
  g.restore()
}
