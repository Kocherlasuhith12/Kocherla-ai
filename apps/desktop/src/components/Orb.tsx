import { useEffect, useRef } from 'react'
import type { VoiceState } from '../lib/voice'

// The assistant's presence: a frosted-glass disc with slow colour moving behind it, wrapped
// in three flowing wave lines. The waves follow the microphone while listening and the
// assistant's own voice while speaking. Colours per state live in index.css (.orb[data-state]).

const VB = 400 // SVG viewBox size
const C = VB / 2
const R = 148 // radius of the wave ring
const POINTS = 192

// Each wave: two whole-number lobes (so the loop closes seamlessly), their speeds and a phase.
const WAVES = [
  { k1: 3, k2: 5, s1: 0.9, s2: 0.6, p: 0, colour: 'var(--orb-1)', width: 2.2 },
  { k1: 4, k2: 7, s1: -0.7, s2: 0.9, p: 2.1, colour: 'var(--orb-2)', width: 1.8 },
  { k1: 2, k2: 6, s1: 0.5, s2: -1.1, p: 4.2, colour: 'var(--orb-3)', width: 1.4 },
] as const

// Wave height (viewBox units) and speed per state.
const MOTION: Record<VoiceState, { amp: number; speed: number }> = {
  off: { amp: 0, speed: 0.15 },
  idle: { amp: 7, speed: 0.5 },
  listening: { amp: 9, speed: 1.1 },
  thinking: { amp: 10, speed: 2.4 },
  speaking: { amp: 9, speed: 1.5 },
}

function wavePath(t: number, amp: number, w: (typeof WAVES)[number], i: number): string {
  let d = ''
  for (let n = 0; n <= POINTS; n++) {
    const a = (n / POINTS) * Math.PI * 2
    const wobble = Math.sin(a * w.k1 + t * w.s1 + w.p) * 0.6 + Math.sin(a * w.k2 + t * w.s2 + w.p * 1.7) * 0.4
    const r = R + i * 2.5 + amp * wobble
    d += `${n ? 'L' : 'M'}${(C + r * Math.cos(a)).toFixed(2)} ${(C + r * Math.sin(a)).toFixed(2)}`
  }
  return d + 'Z'
}

export function Orb({ state, level, outputLevel }: { state: VoiceState; level: number; outputLevel?: () => number }) {
  const paths = useRef<(SVGPathElement | null)[]>([])
  const glows = useRef<(SVGPathElement | null)[]>([])
  const core = useRef<HTMLDivElement>(null)
  const live = useRef({ state, level, outputLevel })
  useEffect(() => {
    live.current = { state, level, outputLevel }
  })

  useEffect(() => {
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    let raf = 0
    let t = 1.3
    let last = performance.now()
    let amp = MOTION[live.current.state].amp // start at rest height, no flat first frame
    let energy = 0
    const frame = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000)
      last = now
      const { state: s, level: mic, outputLevel: out } = live.current
      const m = MOTION[s]
      // Energy 0..1 from the mic (listening) or the assistant's voice (speaking).
      const raw = s === 'listening' ? Math.min(1, mic * 6) : s === 'speaking' ? Math.min(1, (out?.() ?? 0) * 5) : 0
      energy += (raw - energy) * (raw > energy ? 0.35 : 0.08)
      const target = m.amp + energy * (s === 'speaking' ? 26 : 30)
      amp += (target - amp) * 0.1
      t += dt * (m.speed + energy * 1.5)
      WAVES.forEach((w, i) => {
        const d = wavePath(t, amp * (1 - i * 0.18), w, i)
        paths.current.at(i)?.setAttribute('d', d)
        glows.current.at(i)?.setAttribute('d', d)
      })
      if (core.current) core.current.style.transform = `scale(${1 + energy * 0.12})`
      if (!reduced) raf = requestAnimationFrame(frame)
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [])

  const off = state === 'off'
  const blobSpeed = state === 'thinking' ? 0.45 : state === 'off' ? 3 : 1

  return (
    <div className="orb relative grid aspect-square w-[min(21rem,42vh)] place-items-center" data-state={state} aria-hidden>
      {/* Ambient light behind everything */}
      <div
        className="absolute inset-[12%] rounded-full blur-3xl transition-opacity duration-700"
        style={{
          opacity: 'var(--orb-glow)',
          background: 'radial-gradient(circle, var(--orb-1) 0%, var(--orb-2) 38%, transparent 70%)',
        }}
      />

      {/* Wave ring */}
      <svg viewBox={`0 0 ${VB} ${VB}`} className="absolute inset-0 size-full overflow-visible">
        <defs>
          <filter id="orb-blur" x="-20%" y="-20%" width="140%" height="140%">
            <feGaussianBlur stdDeviation="6" />
          </filter>
        </defs>
        {/* Resting rim, visible when the assistant is off */}
        <circle cx={C} cy={C} r={R} fill="none" stroke="var(--orb-2)" strokeWidth="1" opacity={off ? 0.5 : 0} />
        <g filter="url(#orb-blur)" opacity={off ? 0 : 0.9}>
          {WAVES.map((w, i) => (
            <path key={i} ref={(el) => { glows.current[i] = el }} fill="none" stroke={w.colour} strokeWidth={w.width * 3} />
          ))}
        </g>
        <g opacity={off ? 0.35 : 1} style={{ mixBlendMode: 'normal' }}>
          {WAVES.map((w, i) => (
            <path key={i} ref={(el) => { paths.current[i] = el }} fill="none" stroke={w.colour} strokeWidth={w.width} strokeLinecap="round" />
          ))}
        </g>
        {/* A light that sweeps around the ring while thinking */}
        <g style={{ transformOrigin: 'center', animation: 'orb-spin 1.4s linear infinite' }} opacity={state === 'thinking' ? 1 : 0}>
          <circle cx={C} cy={C} r={R + 3} fill="none" stroke="var(--orb-1)" strokeWidth="3" strokeLinecap="round" strokeDasharray={`70 ${2 * Math.PI * (R + 3) - 70}`} filter="url(#orb-blur)" />
          <circle cx={C} cy={C} r={R + 3} fill="none" stroke="var(--orb-1)" strokeWidth="2" strokeLinecap="round" strokeDasharray={`70 ${2 * Math.PI * (R + 3) - 70}`} />
        </g>
      </svg>

      {/* Colour that the glass blurs */}
      <div ref={core} className="absolute size-[54%] overflow-hidden rounded-full transition-transform duration-150">
        <div className="absolute inset-0 transition-opacity duration-700" style={{ opacity: off ? 0.35 : 1 }}>
          <span className="absolute inset-[8%] rounded-full" style={{ background: 'var(--orb-1)', animation: `blob-a ${9 * blobSpeed}s ease-in-out infinite` }} />
          <span className="absolute inset-[14%] rounded-full" style={{ background: 'var(--orb-2)', animation: `blob-b ${11 * blobSpeed}s ease-in-out infinite` }} />
          <span className="absolute inset-[22%] rounded-full" style={{ background: 'var(--orb-3)', animation: `blob-c ${13 * blobSpeed}s ease-in-out infinite` }} />
        </div>
      </div>

      {/* The glass */}
      <div className="orb-glass relative size-[56%] rounded-full">
        {/* Specular highlight */}
        <span
          className="absolute left-[14%] top-[8%] h-[34%] w-[60%] rounded-full"
          style={{ background: 'radial-gradient(ellipse at 40% 30%, rgb(255 255 255 / 0.5), transparent 70%)', filter: 'blur(4px)' }}
        />
        {/* Inner rim */}
        <span className="absolute inset-[7%] rounded-full border border-white/10" />
      </div>
    </div>
  )
}
