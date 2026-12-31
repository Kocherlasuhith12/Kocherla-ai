import { useEffect, useRef, type HTMLAttributes } from 'react'
import { attachLens } from '../lib/glass'

/**
 * A floating glass surface (menu, page title, player, chat, alerts). Set its corners with a rounded-*
 * class. Never put one inside another: the inner one would have nothing behind it to bend.
 */
export function Glass({ as: Tag = 'div', className = '', ...rest }: HTMLAttributes<HTMLElement> & { as?: 'div' | 'nav' | 'header' | 'section' }) {
  const el = useRef<HTMLElement | null>(null)
  useEffect(() => (el.current ? attachLens(el.current) : undefined), [])
  return <Tag ref={(n: HTMLElement | null) => { el.current = n }} className={`glass ${className}`} {...rest} />
}
