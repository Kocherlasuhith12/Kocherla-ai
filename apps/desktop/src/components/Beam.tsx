import { BorderBeam } from 'border-beam'
import type { ReactElement } from 'react'
import type { Theme } from '../lib/daytime'

// With Windows' animations off the light doesn't travel (see index.css): it stays at the lower right, or in
// the middle of a `line`. The blur is part of the package's animation, so it is given here again.
const STILL = `@media (prefers-reduced-motion: reduce) {
  [data-beam="{id}"] { --beam-angle-{id}: 247deg; --beam-x-{id}: 0.5; --beam-w-{id}: 1.5; }
  [data-beam="{id}"] [data-beam-bloom] { filter: blur(8px); }
}`

/**
 * A light on the edge of one box or button while KOCHERLA is working on something: `md` goes around a box,
 * `sm` around a button, `line` along the lower edge of a one-line field. Nothing is drawn when `on` is false.
 * The package cuts off what stands out of its frame; its light is clipped anyway, and shadows and focus
 * outlines must show, so `overflow` is undone. `lively`: it travels with Windows' animations off, too (in the
 * overlay, where the user asked for it).
 */
export function Beam({ on, size, theme, colors = 'colorful', lively = false, className = '', children }: { on: boolean; size: 'md' | 'sm' | 'line'; theme: Theme; colors?: 'colorful' | 'sunset'; lively?: boolean; className?: string; children: ReactElement }) {
  return (
    <BorderBeam active={on} size={size} theme={theme} colorVariant={colors} css={lively ? undefined : STILL} className={`grid overflow-visible! ${lively ? 'lively' : ''} ${className}`}>
      {children}
    </BorderBeam>
  )
}
