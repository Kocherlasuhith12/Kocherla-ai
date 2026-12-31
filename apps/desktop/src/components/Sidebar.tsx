import { useEffect, useRef, useState } from 'react'
import { useT, type UiLang } from '../lib/i18n'
import { entryName, entryOf, findPages, GROUPS, pageOf, type Page } from '../lib/nav'

/** The menu: beside the page on a wide window, folded away above it on a narrow one. */
export function Sidebar({
  page,
  go,
  searchTalks,
  counts,
  notes,
  loading,
  place,
  online,
  uiLang,
  setUiLang,
  theme,
  setTheme,
}: {
  page: Page
  go: (page: Page) => void
  searchTalks: (text: string) => void
  counts: Partial<Record<Page, number>>
  notes: { text: string; page?: Page }[] // what needs attention; none: everything is ready
  loading: boolean
  place: string
  online: string // the features that use the internet, for whoever wants to know; '': none, or not known yet
  uiLang: UiLang
  setUiLang: (l: UiLang) => void
  theme: 'dark' | 'light'
  setTheme: (t: 'dark' | 'light') => void
}) {
  const L = useT()
  const [open, setOpen] = useState(false) // narrow window only
  const [typed, setTyped] = useState('')
  const menu = useRef<HTMLElement>(null)
  const found = findPages(typed, L)
  const searching = typed.trim() !== ''

  useEffect(() => {
    menu.current?.querySelector('[aria-current="page"]')?.scrollIntoView({ block: 'nearest' })
  }, [page])

  const pick = (id: Page) => {
    setTyped('')
    setOpen(false)
    go(id)
  }
  const pickTalks = () => {
    setOpen(false)
    searchTalks(typed.trim())
    setTyped('')
  }

  const item = (id: Page) => {
    const p = pageOf(id)
    const here = id === (searching ? page : entryOf(page))
    const n = counts[id]
    return (
      <li key={id}>
        <button className={`side-item group ${here ? 'bg-fg font-medium text-canvas' : 'text-soft hover:bg-hover hover:text-fg'}`} onClick={() => pick(id)} aria-current={here ? 'page' : undefined}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden className="shrink-0">
            <path d={p.icon} />
          </svg>
          <span className="min-w-0 truncate">{L(searching ? p.label : entryName(id))}</span>
          {n != null && <span className={`ml-auto pl-2 text-[13px] ${here ? '' : 'text-subtle group-hover:text-soft'}`}>{n}</span>}
        </button>
      </li>
    )
  }

  return (
    <aside className="fit relative z-10 flex shrink-0 flex-col border-b border-line bg-side wide:h-full wide:w-[260px] wide:border-r wide:border-b-0">
      <div className="flex items-center gap-3 px-4 py-3 wide:px-[22px] wide:pb-[18px] wide:pt-6">
        <svg width="34" height="34" viewBox="0 0 36 36" aria-hidden className="shrink-0">
          <rect width="36" height="36" rx="10" className="fill-fg" />
          <path d="M13 9v18M13 19l9-10M15 17l7.5 10" fill="none" className="stroke-canvas" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <span className="text-[19px] font-semibold tracking-[-0.02em]">Kocherla</span>
        <button className="btn-ghost ml-auto min-h-11 wide:hidden" onClick={() => setOpen(!open)} aria-expanded={open} aria-controls="menu">
          {open ? L('Close') : L('Menu')}
        </button>
      </div>

      <div id="menu" className={`min-h-0 flex-1 flex-col wide:flex ${open ? 'flex' : 'hidden'}`}>
        <form
          role="search"
          className="relative mx-4 mb-2.5 shrink-0"
          onSubmit={(e) => {
            e.preventDefault()
            if (found.length) pick(found[0])
            else if (searching) pickTalks()
          }}
        >
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden className="pointer-events-none absolute left-3.5 top-3.5 text-subtle">
            <circle cx="11" cy="11" r="7" />
            <path d="M20 20l-3.5-3.5" />
          </svg>
          <input
            className="ring-focus h-11 w-full rounded-xl border border-line bg-canvas pl-10 pr-3 text-[15px] text-fg placeholder:text-hint focus-visible:outline-offset-0"
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            onKeyDown={(e) => e.key === 'Escape' && setTyped('')}
            placeholder={L('Search')}
            aria-label={L('Search KOCHERLA')}
            maxLength={100}
            autoComplete="off"
            spellCheck={false}
          />
        </form>

        <nav ref={menu} className="nav-scroll fade-scroll min-h-0 flex-1 px-3.5 pb-2 wide:overflow-y-auto" aria-label={L('Main')}>
          {searching ? (
            <>
              <p className="sr-only" role="status">
                {L('{n} found', { n: found.length })}
              </p>
              <ul className="space-y-0.5 pt-2">
                {found.map(item)}
                <li>
                  <button className="side-item text-soft hover:bg-hover hover:text-fg" onClick={pickTalks}>
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden className="shrink-0">
                      <circle cx="11" cy="11" r="7" />
                      <path d="M20 20l-3.5-3.5" />
                    </svg>
                    <span className="min-w-0 py-2 text-left leading-snug">{L('Search conversations for “{text}”', { text: typed.trim() })}</span>
                  </button>
                </li>
              </ul>
            </>
          ) : (
            <div className="sm:grid sm:grid-cols-3 sm:gap-x-3 wide:block">
              {GROUPS.map((g) => (
                <div key={g.title} className="pb-0.5" role="group" aria-label={L(g.title)}>
                  <p className="px-3 pb-2 pt-[18px] text-[13px] leading-[17px] text-subtle" aria-hidden>
                    {L(g.title)}
                  </p>
                  <ul className="space-y-0.5">{g.pages.map(item)}</ul>
                </div>
              ))}
            </div>
          )}
        </nav>

        <div className="group/card mx-4 mb-5 mt-2 flex shrink-0 flex-col gap-2.5 rounded-2xl border border-line bg-surface p-3.5">
          <div className="flex items-start gap-2">
            <div role="status" className="min-w-0 flex-1 space-y-1.5 text-[14px] font-medium">
              {loading ? (
                <p className="text-muted">{L('Loading…')}</p>
              ) : notes.length ? (
                notes.map((n) => (
                  <p key={n.text} className="flex items-start gap-2 leading-snug">
                    <Attention />
                    {n.page ? (
                      <button className="ring-focus rounded text-left underline underline-offset-2" onClick={() => pick(n.page!)}>
                        {n.text}
                      </button>
                    ) : (
                      n.text
                    )}
                  </p>
                ))
              ) : (
                <p className="flex items-center gap-2">
                  <span className="size-2 shrink-0 rounded-full bg-fg" />
                  {L('Everything is ready')}
                </p>
              )}
            </div>
            <ThemeToggle theme={theme} setTheme={setTheme} />
          </div>
          <p className="text-[13px] leading-[1.45] text-muted" title={online && L('Switched on, and using the internet: {list}', { list: online })}>
            {L(place)}
          </p>
          <select
            className="ring-focus h-10 w-full rounded-[10px] border border-line bg-surface px-2.5 text-[14px] text-fg pointer-coarse:h-11"
            value={uiLang}
            onChange={(e) => setUiLang(e.target.value as UiLang)}
            aria-label={L('Interface language')}
          >
            <option value="en">{L('Interface: {language}', { language: 'English' })}</option>
            <option value="te">{L('Interface: {language}', { language: 'తెలుగు' })}</option>
            <option value="hi">{L('Interface: {language}', { language: 'हिन्दी' })}</option>
          </select>
        </div>
      </div>
    </aside>
  )
}

/** Something needs attention: a mark, not a colour. */
function Attention() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden className="mt-0.5 shrink-0">
      <path d="M12 3 2.5 20h19zM12 10v4M12 17v.01" />
    </svg>
  )
}

/** Shows when the pointer or the keyboard comes to the card; always on a touch screen. Settings has the choice too. */
function ThemeToggle({ theme, setTheme }: { theme: 'dark' | 'light'; setTheme: (t: 'dark' | 'light') => void }) {
  const L = useT()
  const dark = theme === 'dark'
  const label = dark ? L('Switch to the white theme') : L('Switch to the dark theme')
  return (
    <button
      className="ring-focus -my-[11px] -mr-2 grid size-10 shrink-0 place-items-center rounded-[10px] text-soft opacity-0 transition hover:bg-hover hover:text-fg focus-visible:opacity-100 group-hover/card:opacity-100 pointer-coarse:-my-[13px] pointer-coarse:size-11 pointer-coarse:opacity-100"
      onClick={() => setTheme(dark ? 'light' : 'dark')}
      title={label}
      aria-label={label}
    >
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden>
        {dark ? (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
          </>
        ) : (
          <path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5Z" />
        )}
      </svg>
    </button>
  )
}
