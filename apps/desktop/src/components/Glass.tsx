import { useContext, useEffect, useRef, type HTMLAttributes } from 'react'
import { attachLens } from '../lib/glass'
import { LookContext } from '../lib/look'

/**
 * A surface that floats over the page (player, chat, alerts): plain, or glass if that look is chosen.
 * Set its corners with a rounded-* class. Never put one inside another: the inner one would have
 * nothing behind it to bend.
 */
export function Glass({ as: Tag = 'div', className = '', ...rest }: HTMLAttributes<HTMLElement> & { as?: 'div' | 'nav' | 'header' | 'section' }) {
  const el = useRef<HTMLElement | null>(null)
  const glass = useContext(LookContext) !== 'solid'
  useEffect(() => (glass && el.current ? attachLens(el.current) : undefined), [glass])
  return <Tag ref={(n: HTMLElement | null) => { el.current = n }} className={`glass ${className}`} {...rest} />
}
