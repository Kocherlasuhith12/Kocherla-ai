import { useEffect, useLayoutEffect, useRef, type KeyboardEvent } from 'react'

/** A choice between a few options: the glass thumb slides to the chosen one. */
export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T | null | undefined
  options: readonly { id: T; label: string }[]
  onChange: (id: T) => void
}) {
  const box = useRef<HTMLDivElement>(null)
  const thumb = useRef<HTMLSpanElement>(null)

  const place = () => {
    const b = box.current?.querySelector<HTMLElement>('[aria-checked="true"]')
    if (!thumb.current) return
    thumb.current.style.opacity = b ? '1' : '0'
    if (!b?.offsetWidth) return
    thumb.current.style.width = `${b.offsetWidth}px`
    thumb.current.style.transform = `translateX(${b.offsetLeft}px)`
  }
  useLayoutEffect(place)
  useEffect(() => {
    // the widths change with the interface language and when the fonts arrive
    const watch = new ResizeObserver(place)
    watch.observe(box.current!)
    return () => watch.disconnect()
  }, [])

  const keys = (e: KeyboardEvent) => {
    const step = e.key === 'ArrowRight' || e.key === 'ArrowDown' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowUp' ? -1 : 0
    if (!step) return
    e.preventDefault()
    const i = (options.findIndex((o) => o.id === value) + step + options.length) % options.length
    onChange(options[i].id)
    box.current?.querySelectorAll<HTMLElement>('[role="radio"]')[i]?.focus()
  }

  return (
    <div ref={box} className="seg" role="radiogroup" aria-label={label} onKeyDown={keys}>
      <span ref={thumb} className="seg-thumb" aria-hidden />
      {options.map((o, i) => (
        <button
          key={o.id}
          type="button"
          role="radio"
          aria-checked={value === o.id}
          tabIndex={value === o.id || (value == null && i === 0) ? 0 : -1}
          onClick={() => onChange(o.id)}
        >
          {o.label}
        </button>
      ))}
    </div>
  )
}
