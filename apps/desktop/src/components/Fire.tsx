import { useEffect, useRef } from 'react'
import { advance, drawOrb, drawWave, newFire, type Fire, type Mood } from '../lib/fire'

/** What KOCHERLA does now and how loud the voice is (0..1). It is asked for every frame. */
export type Sense = () => { mood: Mood; level: number }

const reduced = window.matchMedia('(prefers-reduced-motion: reduce)')

function useFire(width: number, height: number, sense: Sense, draw: (g: CanvasRenderingContext2D, f: Fire) => void) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const paint = useRef(draw)
  useEffect(() => {
    paint.current = draw
  })
  useEffect(() => {
    const el = canvas.current
    const g = el?.getContext('2d')
    if (!el || !g) return
    const f = newFire()
    let raf = 0
    let last = performance.now()
    let sharp = 0 // screen pixels per CSS px, as the canvas is now
    const frame = (now: number) => {
      raf = requestAnimationFrame(frame)
      const { mood, level } = sense()
      const dt = (now - last) / 1000
      // it waits on the screen all day: about 20 pictures a second are enough for its slow drift then
      if (mood === 'idle' && !f.level && !f.open && !f.think && dt < 0.045) return
      last = now
      const resized = sharp !== window.devicePixelRatio
      if (resized) {
        sharp = window.devicePixelRatio
        el.width = Math.round(width * sharp)
        el.height = Math.round(height * sharp)
      }
      if (!advance(f, Math.min(dt, 0.05), mood, level, reduced.matches) && !resized) return
      g.setTransform(1, 0, 0, 1, 0, 0)
      g.clearRect(0, 0, el.width, el.height) // all of it: at 125 % a column of pixels lies half outside `width`
      g.setTransform(sharp, 0, 0, sharp, 0, 0)
      paint.current(g, f)
    }
    raf = requestAnimationFrame(frame)
    return () => cancelAnimationFrame(raf)
  }, [width, height, sense])
  return <canvas ref={canvas} className="pointer-events-none block max-w-none" style={{ width, height }} aria-hidden />
}

/** KOCHERLA's orb and its ring of light in the overlay. The square around them (`size`) has room for the glow. */
export function FireOrb({ size, orb, ring, sense }: { size: number; orb: number; ring: number; sense: Sense }) {
  return useFire(size, size, sense, (g, f) => drawOrb(g, size, orb, ring, f))
}

/** The wave beside it: your voice while listening, KOCHERLA's own while speaking. */
export function FireWave({ width, height, sense }: { width: number; height: number; sense: Sense }) {
  return useFire(width, height, sense, (g, f) => drawWave(g, width, height, f))
}
