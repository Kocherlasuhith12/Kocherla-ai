import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, runTool, type ToolResult } from '../lib/api'
import { useFmt, useT } from '../lib/i18n'
import {
  clock,
  downloadPercent,
  LANGUAGE_LABEL,
  musicSocketUrl,
  nextRepeat,
  shownPosition,
  sourceBadge,
  type DownloadJob,
  type Facet,
  type LibraryStats,
  type MusicSettings,
  type MusicTrack,
  type NowPlaying,
  type OnlineResult,
  type Playlist,
  type QueueItem,
} from '../lib/music'
import { Empty, ErrorText, Section, Stat } from '../components/ui'

type Tab = 'library' | 'playlists' | 'recent' | 'queue' | 'online' | 'settings'
const TABS: { id: Tab; label: string }[] = [
  { id: 'library', label: 'Library' },
  { id: 'playlists', label: 'Playlists' },
  { id: 'recent', label: 'Recently played' },
  { id: 'queue', label: 'Queue' },
  { id: 'online', label: 'Online & downloads' },
  { id: 'settings', label: 'Music settings' },
]

/** Live player status and download progress over /ws/music, with polling if the socket is unavailable. */
function useMusicLive() {
  const [status, setStatus] = useState<NowPlaying | null>(null)
  const [downloads, setDownloads] = useState<DownloadJob[]>([])
  const [live, setLive] = useState(false)
  useEffect(() => {
    let ws: WebSocket | null = null
    let stopped = false
    let poll: ReturnType<typeof setTimeout> | undefined
    let retry: ReturnType<typeof setTimeout> | undefined
    const pollOnce = async () => {
      try {
        setStatus(await api.get<NowPlaying>('/api/music/status'))
        setDownloads(await api.get<DownloadJob[]>('/api/music/downloads'))
      } catch {
        /* the service is restarting */
      }
      if (!stopped && !ws) poll = setTimeout(pollOnce, 2000)
    }
    const connect = () => {
      if (stopped) return
      const s = new WebSocket(musicSocketUrl(location))
      s.onopen = () => {
        ws = s
        setLive(true)
        clearTimeout(poll)
      }
      s.onmessage = (e) => {
        const m = JSON.parse(e.data as string)
        if (m.type === 'status') setStatus(m.data)
        if (m.type === 'downloads') setDownloads(m.data)
      }
      s.onclose = () => {
        const wasOpen = ws === s
        ws = null
        setLive(false)
        if (stopped) return
        if (wasOpen) void pollOnce()
        retry = setTimeout(connect, 5000)
      }
    }
    void pollOnce()
    connect()
    return () => {
      stopped = true
      clearTimeout(poll)
      clearTimeout(retry)
      ws?.close()
    }
  }, [])
  return { status, downloads, live, setStatus }
}

/** The Music Hub: library, playlists, queue, online catalogue and downloads, player controls. */
export function MusicPage() {
  const L = useT()
  const { status, downloads, live } = useMusicLive()
  const [tab, setTab] = useState<Tab>(() => (sessionStorage.getItem('musicTab') as Tab) || 'library')
  const [err, setErr] = useState<string | null>(null)
  const [playlists, setPlaylists] = useState<Playlist[]>([])
  const loadPlaylists = useCallback(() => api.get<Playlist[]>('/api/music/playlists').then(setPlaylists).catch(() => {}), [])
  useEffect(() => {
    void loadPlaylists()
  }, [loadPlaylists])
  useEffect(() => sessionStorage.setItem('musicTab', tab), [tab])

  /** Run an action; show its error (never claim success for an unverified result). */
  const act = useCallback(
    async (fn: () => Promise<unknown>) => {
      setErr(null)
      try {
        const r = (await fn()) as ToolResult | undefined
        if (r && typeof r === 'object' && 'status' in r) {
          if (r.status === 'error') setErr(r.error ?? L('That did not work.'))
          else if (r.status === 'unverified') setErr(L('KOCHERLA tried, but could not confirm it worked: {note}', { note: r.verification ?? '' }))
        }
        return r
      } catch (e) {
        setErr(e instanceof Error ? e.message : String(e))
      }
    },
    [L],
  )

  return (
    <div className="space-y-6">
      <NowPlayingPanel st={status} act={act} live={live} />
      <ErrorText error={err} />
      <div className="flex flex-wrap gap-1.5" role="tablist" aria-label={L('Music sections')}>
        {TABS.map((t) => (
          <button
            key={t.id}
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id)}
            className={`indic rounded-full px-3.5 py-1.5 text-sm transition ${
              tab === t.id ? 'bg-contrast/[0.08] font-medium text-fg' : 'text-muted hover:bg-contrast/[0.04] hover:text-fg'
            }`}
          >
            {L(t.label)}
            {t.id === 'online' && downloads.some((d) => d.state === 'downloading' || d.state === 'verifying') && (
              <span className="ml-1.5 inline-block size-1.5 rounded-full bg-teal align-middle" aria-label={L('Downloading')} />
            )}
          </button>
        ))}
      </div>
      {tab === 'library' && <LibraryTab act={act} playlists={playlists} onPlaylists={loadPlaylists} />}
      {tab === 'playlists' && <PlaylistsTab act={act} playlists={playlists} reload={loadPlaylists} />}
      {tab === 'recent' && <RecentTab act={act} />}
      {tab === 'queue' && <QueueTab act={act} st={status} />}
      {tab === 'online' && <OnlineTab act={act} downloads={downloads} goSettings={() => setTab('settings')} />}
      {tab === 'settings' && <SettingsTab act={act} />}
    </div>
  )
}

// -- now playing -----------------------------------------------------------------------------
function NowPlayingPanel({ st, act, live }: { st: NowPlaying | null; act: Act; live: boolean }) {
  const L = useT()
  const [drag, setDrag] = useState<number | null>(null)
  const [vol, setVol] = useState<number | null>(null)
  const t = st?.track
  const active = st?.state === 'playing' || st?.state === 'paused'
  const playing = st?.state === 'playing'
  const dur = t?.duration_s ?? null
  const pos = shownPosition(st?.position_s ?? 0, drag, dur)
  const badge = t ? sourceBadge(t.source, t.offline) : null
  const volume = vol ?? Math.round((st?.volume ?? 0.8) * 100)

  const control = (action: string) => act(() => api.post('/api/music/control', { action }))
  return (
    <section className="panel overflow-hidden" aria-label={L('Now playing')}>
      <div className="flex flex-col gap-5 p-5 md:flex-row md:items-center">
        <Artwork id={t?.has_art ? t.id : ''} size="lg" />
        <div className="min-w-0 flex-1 space-y-3">
          <div className="min-w-0">
            <p className="label">{active ? (playing ? L('Now playing') : L('Paused')) : L('Nothing playing')}</p>
            <p className="indic mt-1 truncate text-xl font-semibold">{t && active ? t.title : L('Pick a song, or say “play Telugu songs”')}</p>
            {t && active && (
              <p className="indic truncate text-sm text-muted">{[t.artist, t.album].filter(Boolean).join(' · ') || L('Unknown artist')}</p>
            )}
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              {badge && active && <span className={`chip ${badge.tone === 'teal' ? '!border-teal/40 !text-teal' : badge.tone === 'indigo' ? '!border-indigo-glow/40 !text-indigo-glow' : ''}`}>{L(badge.label)}</span>}
              {t?.license && active && <span className="chip">{t.license}</span>}
              {t?.language && active && <span className="chip">{L(LANGUAGE_LABEL[t.language] ?? t.language)}</span>}
              {st?.ducked && active && <span className="chip" title={L('The music is lowered while KOCHERLA listens or speaks')}>{L('Lowered for voice')}</span>}
              {st && active && <span className="chip">{L('{i} of {n}', { i: st.index + 1, n: st.queue_length })}</span>}
              <span className="chip" title={live ? L('Live updates') : L('Updating every 2 seconds')}>
                <span className={`size-1.5 rounded-full ${live ? 'bg-teal' : 'bg-subtle'}`} />
                {st?.online_enabled ? L('Online music on') : L('Offline only')}
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="w-12 text-right text-xs tabular-nums text-muted">{clock(active ? pos : 0)}</span>
            <input
              type="range"
              className="h-1 flex-1 cursor-pointer accent-teal"
              min={0}
              max={dur ?? 0}
              step={1}
              value={active ? pos : 0}
              disabled={!active || !dur}
              aria-label={L('Playback position')}
              onChange={(e) => setDrag(Number(e.target.value))}
              onPointerUp={() => {
                if (drag != null) void act(() => api.post('/api/music/seek', { position_s: drag })).finally(() => setDrag(null))
              }}
              onKeyUp={() => {
                if (drag != null) void act(() => api.post('/api/music/seek', { position_s: drag })).finally(() => setDrag(null))
              }}
            />
            <span className="w-12 text-xs tabular-nums text-muted">{clock(active ? dur : 0)}</span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Toggle
              on={!!st?.shuffle}
              label={L('Shuffle')}
              d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5"
              onClick={() => act(() => api.post('/api/music/mode', { shuffle: !st?.shuffle }))}
            />
            <IconBtn label={L('Previous')} disabled={!active} onClick={() => control('previous')} d="M19 20 9 12l10-8v16ZM5 19V5" />
            <button
              className="btn-primary !size-11 !p-0"
              disabled={!active && !(st && st.queue_length)}
              onClick={() => control(active ? (playing ? 'pause' : 'resume') : 'play_queue')}
              aria-label={playing ? L('Pause') : L('Play')}
              title={playing ? L('Pause') : L('Play')}
            >
              <svg width="17" height="17" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
                {playing ? <path d="M6 4h4v16H6zM14 4h4v16h-4z" /> : <path d="M7 4v16l13-8L7 4Z" />}
              </svg>
            </button>
            <IconBtn label={L('Next')} disabled={!active} onClick={() => control('next')} d="m5 4 10 8-10 8V4ZM19 5v14" />
            <IconBtn label={L('Stop')} disabled={!active} onClick={() => control('stop')} d="M6 6h12v12H6z" />
            <Toggle
              on={st?.repeat !== 'off' && !!st}
              label={st?.repeat === 'one' ? L('Repeat this song') : st?.repeat === 'all' ? L('Repeat all') : L('Repeat off')}
              d="M17 2l4 4-4 4M3 11V9a3 3 0 0 1 3-3h15M7 22l-4-4 4-4M21 13v2a3 3 0 0 1-3 3H3"
              badge={st?.repeat === 'one' ? '1' : undefined}
              onClick={() => act(() => api.post('/api/music/mode', { repeat: nextRepeat(st?.repeat ?? 'off') }))}
            />
            {t?.id && active && (
              <Toggle
                on={!!t.favourite}
                label={t.favourite ? L('Remove from favourites') : L('Add to favourites')}
                d="M12 21s-7-4.5-9.5-9A5.5 5.5 0 0 1 12 6a5.5 5.5 0 0 1 9.5 6c-2.5 4.5-9.5 9-9.5 9Z"
                onClick={() => act(() => api.post(`/api/music/tracks/${t.id}/favourite`, { on: !t.favourite }))}
              />
            )}
            <label className="ml-auto flex items-center gap-2 text-xs text-muted" title={L('Music volume (separate from the system volume)')}>
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden>
                <path d="M11 5 6 9H2v6h4l5 4V5ZM15.5 8.5a5 5 0 0 1 0 7" />
              </svg>
              <span className="sr-only">{L('Music volume')}</span>
              <input
                type="range"
                className="h-1 w-28 cursor-pointer accent-teal"
                min={0}
                max={100}
                value={volume}
                onChange={(e) => setVol(Number(e.target.value))}
                onPointerUp={() => vol != null && void act(() => api.post('/api/music/volume', { level: vol })).finally(() => setVol(null))}
                onKeyUp={() => vol != null && void act(() => api.post('/api/music/volume', { level: vol })).finally(() => setVol(null))}
              />
              <span className="w-8 tabular-nums">{volume}%</span>
            </label>
          </div>
          {st?.error && st.state === 'error' && <p className="text-xs text-kumkum">{st.error}</p>}
        </div>
      </div>
    </section>
  )
}

// -- library ----------------------------------------------------------------------------------
type Act = (fn: () => Promise<unknown>) => Promise<unknown>

function LibraryTab({ act, playlists, onPlaylists }: { act: Act; playlists: Playlist[]; onPlaylists: () => void }) {
  const L = useT()
  const [q, setQ] = useState('')
  const [filters, setFilters] = useState({ artist: '', album: '', genre: '', language: '', favourites: false })
  const [items, setItems] = useState<MusicTrack[] | null>(null)
  const [stats, setStats] = useState<LibraryStats | null>(null)
  const [facets, setFacets] = useState<Record<string, Facet[]>>({})
  const [scanning, setScanning] = useState(false)
  const seq = useRef(0)

  const load = useCallback(async () => {
    const n = ++seq.current
    const p = new URLSearchParams({ q, ...Object.fromEntries(Object.entries(filters).map(([k, v]) => [k, String(v)])), limit: '500' })
    if (!filters.favourites) p.delete('favourites')
    const r = await api.get<{ items: MusicTrack[]; stats: LibraryStats }>(`/api/music/library?${p}`)
    if (n === seq.current) {
      setItems(r.items)
      setStats(r.stats)
    }
  }, [q, filters])
  useEffect(() => {
    const id = setTimeout(() => void load().catch(() => {}), 200)
    return () => clearTimeout(id)
  }, [load])
  useEffect(() => {
    void api.get<Record<string, Facet[]>>('/api/music/facets').then(setFacets).catch(() => {})
  }, [stats?.tracks])

  const scan = async () => {
    setScanning(true)
    await act(() => api.post('/api/music/scan'))
    setScanning(false)
    await load()
  }
  const playFrom = (i: number, shuffle = false) =>
    items && act(() => api.post('/api/music/play', { track_ids: items.map((t) => t.id), start: i, shuffle }))

  return (
    <Section
      title={L('Library')}
      subtitle={stats ? L('{n} songs on this device · plays without internet', { n: stats.tracks }) : undefined}
      action={
        <div className="flex gap-2">
          <button className="btn-ghost" disabled={!items?.length} onClick={() => playFrom(0, true)}>
            {L('Shuffle all')}
          </button>
          <button className="btn-ghost" onClick={scan} disabled={scanning}>
            {scanning ? L('Scanning…') : L('Rescan folders')}
          </button>
        </div>
      }
    >
      <div className="mb-4 grid gap-2 md:grid-cols-[2fr_1fr_1fr_1fr_1fr_auto]">
        <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={L('Search songs, artists, movies, composers…')} aria-label={L('Search music')} />
        {(['artist', 'album', 'genre', 'language'] as const).map((k) => (
          <select key={k} className="input" value={filters[k]} onChange={(e) => setFilters({ ...filters, [k]: e.target.value })} aria-label={L(FILTER_LABEL[k])}>
            <option value="">{L(FILTER_ALL[k])}</option>
            {(facets[`${k === 'album' ? 'albums' : k === 'artist' ? 'artists' : k === 'genre' ? 'genres' : 'languages'}`] ?? []).map((f) => (
              <option key={f.value} value={f.value}>
                {k === 'language' ? L(LANGUAGE_LABEL[f.value] ?? f.value) : f.value} ({f.n})
              </option>
            ))}
          </select>
        ))}
        <label className="flex items-center gap-2 whitespace-nowrap px-1 text-sm text-muted">
          <input type="checkbox" checked={filters.favourites} onChange={(e) => setFilters({ ...filters, favourites: e.target.checked })} />
          {L('Favourites')}
        </label>
      </div>
      {stats && (stats.duplicates > 0 || stats.unreadable > 0 || stats.missing > 0 || stats.skipped_online_only > 0) && (
        <p className="indic mb-3 text-xs text-subtle">
          {[
            stats.duplicates && L('{n} duplicates hidden', { n: stats.duplicates }),
            stats.unreadable && L('{n} files could not be read', { n: stats.unreadable }),
            stats.missing && L('{n} files are missing', { n: stats.missing }),
            stats.skipped_online_only && L('{n} OneDrive online-only files skipped', { n: stats.skipped_online_only }),
          ]
            .filter(Boolean)
            .join(' · ')}
        </p>
      )}
      {items === null ? (
        <Empty>{L('Loading…')}</Empty>
      ) : items.length === 0 ? (
        <Empty>
          {stats?.tracks
            ? L('No songs match.')
            : L('No songs yet. Put music files (MP3, M4A, FLAC, WAV, OGG) in your Music folder, then rescan.')}
        </Empty>
      ) : (
        <TrackList items={items} act={act} onPlay={(i) => playFrom(i)} playlists={playlists} onPlaylists={onPlaylists} onChange={load} />
      )}
    </Section>
  )
}
const FILTER_LABEL = { artist: 'Artist', album: 'Album or movie', genre: 'Genre', language: 'Language' } as const
const FILTER_ALL = { artist: 'All artists', album: 'All albums', genre: 'All genres', language: 'All languages' } as const

function TrackList({
  items,
  act,
  onPlay,
  playlists,
  onPlaylists,
  onChange,
  extra,
}: {
  items: MusicTrack[]
  act: Act
  onPlay: (i: number) => void
  playlists?: Playlist[]
  onPlaylists?: () => void
  onChange?: () => void
  extra?: (t: MusicTrack, i: number) => ReactNode
}) {
  const L = useT()
  return (
    <ul className="divide-y divide-line">
      {items.map((t, i) => (
        <li key={`${t.id}-${t.pos ?? i}`} className="group flex items-center gap-3 py-2">
          <button className="relative shrink-0" onClick={() => onPlay(i)} aria-label={L('Play {title}', { title: t.title })} title={L('Play')}>
            <Artwork id={t.has_art ? t.id : ''} size="sm" />
            <span className="absolute inset-0 grid place-items-center rounded-lg bg-black/50 text-white opacity-0 transition group-hover:opacity-100">
              <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
                <path d="M7 4v16l13-8L7 4Z" />
              </svg>
            </span>
          </button>
          <div className="min-w-0 flex-1">
            <p className={`indic truncate text-sm font-medium ${t.missing ? 'text-subtle line-through' : ''}`}>{t.title}</p>
            <p className="indic truncate text-xs text-muted">
              {[t.artist, t.album].filter(Boolean).join(' · ') || L('Unknown artist')}
              {t.source === 'download' && <span className="text-subtle"> · {L('Downloaded')}{t.license ? ` (${t.license})` : ''}</span>}
            </p>
          </div>
          <span className="hidden text-xs tabular-nums text-subtle sm:inline">{clock(t.duration_s)}</span>
          <span className="chip !border-teal/30 !text-teal hidden md:inline-flex" title={L('Plays without internet')}>{L('Offline')}</span>
          <button
            className={`btn-ghost !size-8 !p-0 ${t.favourite ? '!text-kumkum' : ''}`}
            aria-label={t.favourite ? L('Remove from favourites') : L('Add to favourites')}
            title={t.favourite ? L('Remove from favourites') : L('Add to favourites')}
            onClick={async () => {
              await act(() => api.post(`/api/music/tracks/${t.id}/favourite`, { on: !t.favourite }))
              onChange?.()
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill={t.favourite ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth="1.8" aria-hidden>
              <path d="M12 21s-7-4.5-9.5-9A5.5 5.5 0 0 1 12 6a5.5 5.5 0 0 1 9.5 6c-2.5 4.5-9.5 9-9.5 9Z" />
            </svg>
          </button>
          <button
            className="btn-ghost !size-8 !p-0"
            aria-label={L('Add to queue')}
            title={L('Add to queue')}
            onClick={() => act(() => api.post('/api/music/queue', { track_ids: [t.id] }))}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden>
              <path d="M3 6h12M3 12h12M3 18h7M18 15v6M15 18h6" />
            </svg>
          </button>
          {playlists && (
            <select
              className="input !w-auto !rounded-full !py-1 text-xs"
              value=""
              aria-label={L('Add to a playlist')}
              onChange={async (e) => {
                const pid = e.target.value
                if (!pid) return
                await act(() => api.post(`/api/music/playlists/${pid}/tracks`, { track_ids: [t.id] }))
                onPlaylists?.()
              }}
            >
              <option value="">{L('+ Playlist')}</option>
              {playlists.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          )}
          {extra?.(t, i)}
        </li>
      ))}
    </ul>
  )
}

// -- playlists ---------------------------------------------------------------------------------
function PlaylistsTab({ act, playlists, reload }: { act: Act; playlists: Playlist[]; reload: () => void }) {
  const L = useT()
  const [name, setName] = useState('')
  const [open, setOpen] = useState<string | null>(null)
  const [items, setItems] = useState<MusicTrack[]>([])
  const [rename, setRename] = useState('')
  const [confirmDelete, setConfirmDelete] = useState(false)
  const cur = playlists.find((p) => p.id === open)

  const loadItems = useCallback(async () => {
    if (!open) return
    const r = await api.get<{ items: MusicTrack[] }>(`/api/music/playlists/${open}`)
    setItems(r.items)
  }, [open])
  useEffect(() => {
    if (!open) return
    let current = true
    api
      .get<{ items: MusicTrack[] }>(`/api/music/playlists/${open}`)
      .then((r) => current && setItems(r.items))
      .catch(() => {})
    return () => {
      current = false
    }
  }, [open])
  const choose = (p: Playlist) => {
    setOpen(p.id)
    setRename(p.name)
    setConfirmDelete(false)
  }

  return (
    <div className="grid gap-6 md:grid-cols-[280px_1fr]">
      <Section title={L('Playlists')} subtitle={L('Say “create a gym playlist”, or make one here.')}>
        <form
          className="mb-3 flex gap-2"
          onSubmit={async (e) => {
            e.preventDefault()
            if (!name.trim()) return
            await act(() => api.post('/api/music/playlists', { name }))
            setName('')
            reload()
          }}
        >
          <input className="input" value={name} onChange={(e) => setName(e.target.value)} placeholder={L('New playlist name')} aria-label={L('New playlist name')} maxLength={80} />
          <button className="btn-primary" disabled={!name.trim()}>
            {L('Create')}
          </button>
        </form>
        {playlists.length === 0 ? (
          <Empty>{L('No playlists yet.')}</Empty>
        ) : (
          <ul className="space-y-1">
            {playlists.map((p) => (
              <li key={p.id}>
                <button
                  onClick={() => choose(p)}
                  className={`indic flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-sm transition ${
                    open === p.id ? 'bg-contrast/[0.07] font-medium' : 'hover:bg-contrast/[0.04]'
                  }`}
                >
                  <span className="truncate">{p.name}</span>
                  <span className="text-xs text-subtle">{L('{n} songs', { n: p.n })}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </Section>
      {cur ? (
        <Section
          title={cur.name}
          subtitle={L('{n} songs', { n: items.length })}
          action={
            <div className="flex gap-2">
              <button className="btn-primary" disabled={!items.length} onClick={() => act(() => api.post('/api/music/play', { playlist: cur.name }))}>
                {L('Play')}
              </button>
              <button className="btn-ghost" disabled={!items.length} onClick={() => act(() => api.post('/api/music/play', { playlist: cur.name, shuffle: true }))}>
                {L('Shuffle')}
              </button>
              {confirmDelete ? (
                <button
                  className="btn-danger"
                  onClick={async () => {
                    await act(() => api.del(`/api/music/playlists/${cur.id}`))
                    setOpen(null)
                    reload()
                  }}
                >
                  {L('Delete “{name}”?', { name: cur.name })}
                </button>
              ) : (
                <button className="btn-ghost" onClick={() => setConfirmDelete(true)}>
                  {L('Delete')}
                </button>
              )}
            </div>
          }
        >
          <form
            className="mb-3 flex gap-2"
            onSubmit={async (e) => {
              e.preventDefault()
              await act(() => api.patch(`/api/music/playlists/${cur.id}`, { name: rename }))
              reload()
            }}
          >
            <input className="input" value={rename} onChange={(e) => setRename(e.target.value)} aria-label={L('Playlist name')} maxLength={80} />
            <button className="btn-ghost" disabled={!rename.trim() || rename.trim() === cur.name}>
              {L('Rename')}
            </button>
          </form>
          {items.length === 0 ? (
            <Empty>{L('Add songs from the Library with “+ Playlist”, or say “add this song to the {name} playlist”.', { name: cur.name })}</Empty>
          ) : (
            <TrackList
              items={items}
              act={act}
              onPlay={(i) => act(() => api.post('/api/music/play', { track_ids: items.map((t) => t.id), start: i }))}
              onChange={loadItems}
              extra={(t) => (
                <IconBtn
                  label={L('Remove from playlist')}
                  d="M6 6l12 12M18 6 6 18"
                  onClick={async () => {
                    await act(() => api.del(`/api/music/playlists/${cur.id}/tracks/${t.pos}`))
                    await loadItems()
                    reload()
                  }}
                />
              )}
            />
          )}
        </Section>
      ) : (
        <Section title={L('Pick a playlist')}>
          <Empty>{L('Choose a playlist on the left to see its songs.')}</Empty>
        </Section>
      )}
    </div>
  )
}

// -- recently played --------------------------------------------------------------------------------
function RecentTab({ act }: { act: Act }) {
  const L = useT()
  const f = useFmt()
  const [items, setItems] = useState<MusicTrack[] | null>(null)
  useEffect(() => {
    void api.get<MusicTrack[]>('/api/music/recent?limit=50').then(setItems).catch(() => setItems([]))
  }, [])
  return (
    <Section title={L('Recently played')} subtitle={L('Kept on this device only. “Erase all data” in Settings clears it.')}>
      {!items ? (
        <Empty>{L('Loading…')}</Empty>
      ) : items.length === 0 ? (
        <Empty>{L('Nothing played yet.')}</Empty>
      ) : (
        <TrackList
          items={items}
          act={act}
          onPlay={(i) => act(() => api.post('/api/music/play', { track_ids: items.map((t) => t.id), start: i }))}
          extra={(t) => <span className="hidden w-24 text-right text-xs text-subtle lg:inline">{t.played_at ? f.ago(t.played_at) : ''}</span>}
        />
      )}
    </Section>
  )
}

// -- queue -----------------------------------------------------------------------------------------------
function QueueTab({ act, st }: { act: Act; st: NowPlaying | null }) {
  const L = useT()
  const [q, setQ] = useState<{ index: number; state: string; items: QueueItem[] } | null>(null)
  const load = useCallback(() => api.get<{ index: number; state: string; items: QueueItem[] }>('/api/music/queue').then(setQ).catch(() => {}), [])
  useEffect(() => {
    void load()
  }, [load, st?.index, st?.queue_length, st?.state, st?.shuffle])
  const active = q?.state === 'playing' || q?.state === 'paused'
  const run = async (fn: () => Promise<unknown>) => {
    await act(fn)
    await load()
  }
  return (
    <Section
      title={L('Queue')}
      subtitle={active ? L('Up next. Changes apply while the music plays.') : L('The last queue is kept after a restart.')}
      action={
        <div className="flex gap-2">
          {!active && !!q?.items.length && (
            <button className="btn-primary" onClick={() => run(() => api.post('/api/music/control', { action: 'play_queue' }))}>
              {L('Play the queue')}
            </button>
          )}
          <button className="btn-ghost" disabled={!q?.items.length} onClick={() => run(() => api.post('/api/music/queue/clear'))}>
            {active ? L('Clear upcoming') : L('Clear')}
          </button>
        </div>
      }
    >
      {!q?.items.length ? (
        <Empty>{L('The queue is empty. Play a song or press “Add to queue” in the Library.')}</Empty>
      ) : (
        <ol className="divide-y divide-line">
          {q.items.map((it) => {
            const current = it.pos === q.index && active
            return (
              <li key={`${it.pos}-${it.id}`} className={`flex items-center gap-3 py-2 ${it.pos < q.index && active ? 'opacity-50' : ''}`}>
                <span className="w-6 text-right text-xs tabular-nums text-subtle">{current ? '▶' : it.pos + 1}</span>
                <Artwork id={it.has_art ? it.id : ''} size="sm" />
                <button className="min-w-0 flex-1 text-left" onClick={() => run(() => api.post(`/api/music/queue/jump/${it.pos}`))} title={L('Play this now')}>
                  <p className={`indic truncate text-sm ${current ? 'font-semibold text-teal' : 'font-medium'}`}>{it.title}</p>
                  <p className="indic truncate text-xs text-muted">{it.artist || L('Unknown artist')}</p>
                </button>
                <span className="chip">{L(sourceBadge(it.source, it.offline).label)}</span>
                <span className="hidden text-xs tabular-nums text-subtle sm:inline">{clock(it.duration_s)}</span>
                <IconBtn label={L('Move up')} d="m6 15 6-6 6 6" disabled={it.pos === 0} onClick={() => run(() => api.post('/api/music/queue/move', { from_pos: it.pos, to_pos: it.pos - 1 }))} />
                <IconBtn
                  label={L('Move down')}
                  d="m6 9 6 6 6-6"
                  disabled={it.pos === q.items.length - 1}
                  onClick={() => run(() => api.post('/api/music/queue/move', { from_pos: it.pos, to_pos: it.pos + 1 }))}
                />
                <IconBtn label={L('Remove from queue')} d="M6 6l12 12M18 6 6 18" disabled={current} onClick={() => run(() => api.del(`/api/music/queue/${it.pos}`))} />
              </li>
            )
          })}
        </ol>
      )}
    </Section>
  )
}

// -- online catalogue and downloads -------------------------------------------------------------------
function OnlineTab({ act, downloads, goSettings }: { act: Act; downloads: DownloadJob[]; goSettings: () => void }) {
  const L = useT()
  const [settings, setSettings] = useState<MusicSettings | null>(null)
  const [q, setQ] = useState('')
  const [res, setRes] = useState<{ results: OnlineResult[]; errors: { provider: string; error: string }[]; downloads_enabled: boolean } | null>(null)
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    void api.get<MusicSettings>('/api/music/settings').then(setSettings).catch(() => {})
  }, [])
  const search = async () => {
    if (!q.trim()) return
    setBusy(true)
    setRes(null)
    await act(async () => setRes(await api.get(`/api/music/online/search?q=${encodeURIComponent(q.trim())}`)))
    setBusy(false)
  }
  const label = (p: string) => settings?.providers.find((x) => x.name === p)?.label ?? p

  return (
    <div className="space-y-6">
      <Section
        title={L('Find songs online')}
        subtitle={L('Only when you search or ask. Your music folders are always searched first, offline.')}
      >
        {settings && !settings.online_enabled ? (
          <div className="indic rounded-xl border border-line bg-contrast/[0.02] p-4 text-sm text-muted">
            <p>{L('Online music is off, so KOCHERLA never uses the internet for music.')}</p>
            <button className="btn-ghost mt-3" onClick={goSettings}>
              {L('Open Music settings')}
            </button>
          </div>
        ) : (
          <>
            <form
              className="mb-4 flex gap-2"
              onSubmit={(e) => {
                e.preventDefault()
                void search()
              }}
            >
              <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder={L('Song, artist or album')} aria-label={L('Search online music')} maxLength={120} />
              <button className="btn-primary" disabled={busy || !q.trim()}>
                {busy ? L('Searching…') : L('Search')}
              </button>
            </form>
            {res?.errors.map((e) => (
              <p key={e.provider} className="mb-2 text-xs text-kumkum">
                {label(e.provider)}: {e.error}
              </p>
            ))}
            {res && res.results.length === 0 && <Empty>{L('Nothing found that KOCHERLA is allowed to play.')}</Empty>}
            {res && res.results.length > 0 && (
              <ul className="divide-y divide-line">
                {res.results.map((r) => (
                  <li key={`${r.provider}-${r.item_id}-${r.title}`} className="flex flex-wrap items-center gap-3 py-2.5">
                    <div className="min-w-0 flex-1">
                      <p className="indic truncate text-sm font-medium">{r.title}</p>
                      <p className="indic truncate text-xs text-muted">
                        {[r.artist, r.album].filter(Boolean).join(' · ')}
                        {r.duration_s ? ` · ${clock(r.duration_s)}` : ''}
                      </p>
                    </div>
                    <span className="chip">{label(r.provider)}</span>
                    {r.license && (
                      <a className="chip hover:text-fg" href={r.license_url} target="_blank" rel="noreferrer noopener" title={L('Licence')}>
                        {r.license}
                      </a>
                    )}
                    {r.downloadable ? (
                      <button
                        className="btn-ghost !py-1.5"
                        disabled={!res.downloads_enabled}
                        title={res.downloads_enabled ? L('Save it in your music for offline use') : L('Turn on downloads in Music settings')}
                        onClick={() => act(() => api.post('/api/music/downloads', { provider: r.provider, item_id: r.item_id }))}
                      >
                        {L('Download')}
                      </button>
                    ) : (
                      <span className="chip" title={L('This source does not allow downloads')}>{L('No download')}</span>
                    )}
                    {r.provider === 'youtube' && (
                      <button className="btn-ghost !py-1.5" onClick={() => act(() => runTool('youtube_play', { query: q }))}>
                        {L('Open in browser')}
                      </button>
                    )}
                    {r.provider === 'spotify' && (
                      <button className="btn-ghost !py-1.5" onClick={() => act(() => runTool('spotify_open', { query: q }))}>
                        {L('Open Spotify')}
                      </button>
                    )}
                    {r.provider === 'internet_archive' && r.page_url && (
                      <a className="btn-ghost !py-1.5" href={r.page_url} target="_blank" rel="noreferrer noopener">
                        {L('Source page')}
                      </a>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </Section>
      <Section title={L('Downloads')} subtitle={L('Only songs whose licence allows it (Creative Commons or public domain). The source and licence are saved with each file.')}>
        {downloads.length === 0 ? (
          <Empty>{L('No downloads yet.')}</Empty>
        ) : (
          <ul className="divide-y divide-line">
            {downloads.map((d) => {
              const pct = downloadPercent(d)
              return (
                <li key={d.id} className="flex items-center gap-3 py-2.5">
                  <div className="min-w-0 flex-1">
                    <p className="indic truncate text-sm font-medium">{d.title}</p>
                    <p className="truncate text-xs text-muted">
                      {[d.artist, d.license].filter(Boolean).join(' · ')}
                      {d.error && <span className="text-kumkum"> · {d.error}</span>}
                    </p>
                    {(d.state === 'downloading' || d.state === 'verifying') && (
                      <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-contrast/10" role="progressbar" aria-valuenow={pct ?? undefined} aria-valuemin={0} aria-valuemax={100}>
                        <div className={`h-full bg-teal transition-[width] ${pct == null ? 'w-1/3 animate-pulse' : ''}`} style={pct == null ? undefined : { width: `${pct}%` }} />
                      </div>
                    )}
                  </div>
                  <span className={`chip ${d.state === 'done' ? '!border-teal/40 !text-teal' : d.state === 'error' ? '!border-kumkum/40 !text-kumkum' : ''}`}>
                    {L(JOB_STATE[d.state])}
                    {pct != null && d.state === 'downloading' ? ` ${pct}%` : ''}
                  </span>
                  {d.state === 'done' && d.track_id && (
                    <button className="btn-ghost !py-1.5" onClick={() => act(() => api.post('/api/music/play', { track_ids: [d.track_id] }))}>
                      {L('Play')}
                    </button>
                  )}
                  {(d.state === 'queued' || d.state === 'downloading') && (
                    <button className="btn-ghost !py-1.5" onClick={() => act(() => api.del(`/api/music/downloads/${d.id}`))}>
                      {L('Cancel')}
                    </button>
                  )}
                </li>
              )
            })}
          </ul>
        )}
      </Section>
    </div>
  )
}
const JOB_STATE: Record<DownloadJob['state'], string> = {
  queued: 'Waiting',
  downloading: 'Downloading',
  verifying: 'Checking the file',
  done: 'Saved offline',
  error: 'Failed',
  cancelled: 'Cancelled',
}

// -- settings ----------------------------------------------------------------------------------------------
function SettingsTab({ act }: { act: Act }) {
  const L = useT()
  const [s, setS] = useState<MusicSettings | null>(null)
  const [folder, setFolder] = useState('')
  const [folders, setFolders] = useState('')
  const [dups, setDups] = useState<{ id: string; path: string; original_path: string }[]>([])
  const load = useCallback(async () => {
    const r = await api.get<MusicSettings>('/api/music/settings')
    setS(r)
    setFolder(r.download_folder)
    setFolders(r.music_folders.join('\n'))
  }, [])
  useEffect(() => {
    const go = async () => {
      await load()
      setDups(await api.get<typeof dups>('/api/music/duplicates'))
    }
    go().catch(() => {})
  }, [load])
  const save = async (body: Partial<MusicSettings> & { download_folder?: string }) => {
    await act(async () => setS({ ...(await api.put<MusicSettings>('/api/music/settings', body)) }))
  }
  const folderList = useMemo(() => folders.split('\n').map((x) => x.trim()).filter(Boolean), [folders])
  if (!s) return <Empty>{L('Loading…')}</Empty>
  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Section title={L('Online music')} subtitle={L('Off by default. Nothing is sent anywhere unless you turn this on.')}>
        <div className="space-y-3">
          <Check
            on={s.online_enabled}
            onChange={(v) => save({ online_enabled: v })}
            title={L('Use online music when a song is not on this device')}
            hint={L('Searches the Internet Archive (free, licensed audio), then opens YouTube in your browser. Only the song name is sent.')}
          />
          <Check
            on={s.downloads_enabled}
            disabled={!s.online_enabled}
            onChange={(v) => save({ downloads_enabled: v })}
            title={L('Download songs whose licence allows it')}
            hint={L('Creative Commons or public domain only. Never from YouTube or Spotify, and never anything protected by DRM.')}
          />
          <label className="block text-sm">
            <span className="label">{L('Largest download')}</span>
            <select className="input mt-1 !w-40" value={s.max_download_mb} onChange={(e) => save({ max_download_mb: Number(e.target.value) })}>
              {[25, 50, 100, 200, 500].map((n) => (
                <option key={n} value={n}>
                  {n} MB
                </option>
              ))}
            </select>
          </label>
          <form
            className="space-y-1"
            onSubmit={(e) => {
              e.preventDefault()
              void save({ download_folder: folder })
            }}
          >
            <span className="label">{L('Download folder')}</span>
            <div className="flex gap-2">
              <input className="input font-mono text-xs" value={folder} onChange={(e) => setFolder(e.target.value)} aria-label={L('Download folder')} />
              <button className="btn-ghost" disabled={folder === s.download_folder}>
                {L('Save')}
              </button>
            </div>
            <p className="text-xs text-subtle">{L('Downloaded songs are added to your library from here.')}</p>
          </form>
        </div>
      </Section>
      <Section title={L('Music folders')} subtitle={L('KOCHERLA reads only these folders. One folder per line.')}>
        <textarea className="input min-h-24 font-mono text-xs" value={folders} onChange={(e) => setFolders(e.target.value)} aria-label={L('Music folders')} />
        <div className="mt-2 flex gap-2">
          <button
            className="btn-ghost"
            disabled={folderList.join('\n') === s.music_folders.join('\n')}
            onClick={async () => {
              await act(() => api.put('/api/tools/settings', { music_folders: folderList }))
              await load()
            }}
          >
            {L('Save folders and rescan')}
          </button>
        </div>
        <div className="mt-4 space-y-3">
          <Check on={s.monitor_enabled} onChange={(v) => save({ monitor_enabled: v })} title={L('Watch the folders for new songs')} hint={L('Checks every two minutes and reads only new or changed files.')} />
          <Check
            on={s.media_keys_enabled}
            onChange={(v) => save({ media_keys_enabled: v })}
            title={L('Keyboard media keys')}
            hint={
              s.media_keys.supported
                ? L('Play/Pause, Next, Previous and Stop control KOCHERLA while its music plays; other players get them back when it stops.')
                : L('Not available on this system.')
            }
          />
          {!!s.media_keys.held_by_another_app?.length && (
            <p className="text-xs text-kumkum">{L('Another app is using these keys: {keys}', { keys: s.media_keys.held_by_another_app.join(', ') })}</p>
          )}
        </div>
      </Section>
      <Section title={L('Music sources')}>
        <ul className="space-y-3">
          {s.providers.map((p) => (
            <li key={p.name} className="flex items-start gap-3">
              <span className={`mt-1.5 size-2 shrink-0 rounded-full ${!p.online ? 'bg-teal' : s.online_enabled ? 'bg-indigo-glow' : 'bg-subtle'}`} />
              <div>
                <p className="text-sm font-medium">
                  {p.label} <span className="text-xs font-normal text-subtle">· {p.online ? (s.online_enabled ? L('online, allowed') : L('online, off')) : L('offline')}</span>
                </p>
                <p className="text-xs text-muted">{p.notes}</p>
              </div>
            </li>
          ))}
        </ul>
      </Section>
      <Section title={L('Duplicates')} subtitle={L('The same song found twice. Only the first copy is shown and queued; no file is deleted.')}>
        {dups.length === 0 ? (
          <Empty>{L('No duplicates.')}</Empty>
        ) : (
          <ul className="space-y-2 text-xs">
            {dups.slice(0, 50).map((d) => (
              <li key={d.id} className="break-all font-mono text-muted">
                {d.path}
                <br />
                <span className="text-subtle">= {d.original_path}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>
      <div className="lg:col-span-2">
        <LibraryStatsRow />
      </div>
    </div>
  )
}

function LibraryStatsRow() {
  const L = useT()
  const [st, setSt] = useState<LibraryStats | null>(null)
  useEffect(() => {
    void api.get<{ stats: LibraryStats }>('/api/music/library?limit=1').then((r) => setSt(r.stats)).catch(() => {})
  }, [])
  if (!st) return null
  return (
    <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
      <Stat label={L('Songs')} value={st.tracks} />
      <Stat label={L('Favourites')} value={st.favourites} />
      <Stat label={L('Downloaded')} value={st.downloaded} />
      <Stat label={L('Duplicates')} value={st.duplicates} />
      <Stat label={L('Last scan')} value={st.last_scan?.seconds != null ? `${st.last_scan.seconds} s` : '—'} hint={L('Time the last folder scan took')} />
    </div>
  )
}

// -- small pieces ------------------------------------------------------------------------------------------
function Artwork({ id, size }: { id: string; size: 'sm' | 'lg' }) {
  const [failedId, setFailedId] = useState('')  // remembers which id had no picture
  const cls = size === 'lg' ? 'size-28 rounded-2xl' : 'size-10 rounded-lg'
  if (!id || failedId === id)
    return (
      <span className={`grid shrink-0 place-items-center bg-gradient-to-br from-teal/25 to-indigo-glow/25 text-teal ${cls}`} aria-hidden>
        <svg width={size === 'lg' ? 34 : 16} height={size === 'lg' ? 34 : 16} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
          <path d="M9 18V5l12-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0Zm12-2a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z" />
        </svg>
      </span>
    )
  return <img src={`/api/music/art/${id}`} alt="" className={`shrink-0 object-cover ${cls}`} onError={() => setFailedId(id)} loading="lazy" />
}

function IconBtn({ label, d, onClick, disabled }: { label: string; d: string; onClick: () => void; disabled?: boolean }) {
  return (
    <button className="btn-ghost !size-9 !p-0" onClick={onClick} disabled={disabled} aria-label={label} title={label}>
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d={d} />
      </svg>
    </button>
  )
}

function Toggle({ on, label, d, onClick, badge }: { on: boolean; label: string; d: string; onClick: () => void; badge?: string }) {
  return (
    <button
      className={`btn-ghost relative !size-9 !p-0 ${on ? '!border-teal/50 !bg-teal/10 !text-teal' : ''}`}
      onClick={onClick}
      aria-pressed={on}
      aria-label={label}
      title={label}
    >
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
        <path d={d} />
      </svg>
      {badge && <span className="absolute -right-0.5 -top-0.5 grid size-4 place-items-center rounded-full bg-teal text-[9px] font-bold text-canvas">{badge}</span>}
    </button>
  )
}

function Check({ on, onChange, title, hint, disabled }: { on: boolean; onChange: (v: boolean) => void; title: string; hint?: string; disabled?: boolean }) {
  return (
    <label className={`flex items-start gap-3 ${disabled ? 'opacity-50' : ''}`}>
      <input type="checkbox" className="mt-1" checked={on} disabled={disabled} onChange={(e) => onChange(e.target.checked)} />
      <span>
        <span className="indic block text-sm font-medium">{title}</span>
        {hint && <span className="indic block text-xs text-muted">{hint}</span>}
      </span>
    </label>
  )
}
