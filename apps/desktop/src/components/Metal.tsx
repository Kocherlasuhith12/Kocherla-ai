import { MetalFx } from 'metal-fx'
import { useEffect, useMemo, useRef, useState, useSyncExternalStore, type ReactElement, type RefObject } from 'react'
import type { Theme } from '../lib/daytime'

const REDUCED = '(prefers-reduced-motion: reduce)'
const watch = (changed: () => void) => {
  const q = window.matchMedia(REDUCED)
  q.addEventListener('change', changed)
  return () => q.removeEventListener('change', changed)
}

const PRESET = { dark: 'chromatic', light: 'silver' } as const // the chromatic one is blue on white

/**
 * A ring of liquid metal around a round icon, for the one main control of the ask box or of the voice page.
 * It takes away a button's own fill and focus outline, so the frame has them. Without WebGL the frame is a
 * plain round button. `reflect` is a neighbour that catches some of its light (dark theme only). All metal in
 * one window shares one colour: `preset` is for the overlay, which is a window of its own.
 * - The package hides its content until the first picture is drawn: `visible` and `opacity` undo that.
 * - It measures itself after `zoom` (see .fit) and draws before it, so it must stand at its real size: Home
 *   takes the zoom back for it.
 * - While paused it draws nothing new: a new size or coming into view leaves the ring empty, a new theme
 *   leaves the old one. So with Windows' animations off it draws for a moment then, and stands still again.
 */
export function Metal({ theme, preset = PRESET[theme], reflect, className = '', children }: { theme: Theme; preset?: 'chromatic' | 'silver' | 'gold'; reflect?: RefObject<HTMLElement | null>; className?: string; children: ReactElement }) {
  const calm = useSyncExternalStore(watch, () => window.matchMedia(REDUCED).matches)
  const frame = useRef<HTMLDivElement>(null)
  const [still, setStill] = useState(false)
  useEffect(() => {
    if (!calm || !frame.current) return
    let t = 0
    const draw = () => {
      setStill(false)
      clearTimeout(t)
      t = window.setTimeout(() => setStill(true), 250)
    }
    const sized = new ResizeObserver(draw) // both also call once at the start, and not while the window is hidden
    const seen = new IntersectionObserver(draw)
    sized.observe(frame.current)
    seen.observe(frame.current)
    return () => {
      sized.disconnect()
      seen.disconnect()
      clearTimeout(t)
    }
  }, [calm, theme])
  const neighbours = useMemo(() => reflect && [reflect], [reflect]) // a new list would start the reflection again
  return (
    <MetalFx
      ref={frame}
      preset={preset}
      variant="circle"
      innerShadow
      strength={0.9}
      theme={theme}
      paused={calm && still}
      reflectionTargets={neighbours}
      className={`visible! shrink-0 bg-surface! opacity-100! hover:bg-hover! has-disabled:opacity-60! has-focus-visible:outline-2 has-focus-visible:outline-offset-4 has-focus-visible:outline-fg ${className}`}
    >
      {children}
    </MetalFx>
  )
}

/**
 * Keeps the drawing that all metal shares alive while one page takes the place of the other. When the last
 * metal goes and the next one comes in the same step, the package takes the new drawing for the lost old
 * one, and the metal stands still.
 */
export function MetalKeeper({ theme }: { theme: Theme }) {
  return (
    <MetalFx preset={PRESET[theme]} variant="circle" theme={theme} paused disableGlow className="hidden!" aria-hidden>
      <span />
    </MetalFx>
  )
}
