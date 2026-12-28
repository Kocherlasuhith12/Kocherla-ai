// Music Hub: types for /api/music/* and small pure helpers (tested in tests/music.test.ts).

export type Repeat = 'off' | 'one' | 'all'

export interface MusicTrack {
  id: string
  title: string
  artist: string
  album: string
  album_artist?: string
  composer?: string
  genre?: string
  language?: string
  year?: string
  duration_s: number | null
  has_art: boolean
  favourite: boolean
  play_count?: number
  source: string
  license?: string
  license_url?: string
  source_url?: string
  provider?: string
  offline: boolean
  played_at?: number
  pos?: number
  missing?: boolean
}

export interface NowPlaying {
  state: 'stopped' | 'playing' | 'paused' | 'error'
  track:
    | (Pick<MusicTrack, 'id' | 'title' | 'artist' | 'album' | 'duration_s' | 'has_art' | 'source' | 'language'> & {
        license: string
        favourite?: boolean
        offline: boolean
      })
    | null
  index: number
  queue_length: number
  position_s: number
  volume: number
  ducked: boolean
  error: string
  shuffle: boolean
  repeat: Repeat
  online_enabled: boolean
  downloads_active: number
  library: LibraryStats
}

export interface LibraryStats {
  tracks: number
  folders: string[]
  missing: number
  unreadable: number
  duplicates: number
  favourites: number
  downloaded: number
  scanned_at: number
  skipped_online_only: number
  last_scan: { added?: number; updated?: number; unchanged?: number; missing?: number; seconds?: number }
}

export interface QueueItem {
  pos: number
  id: string
  title: string
  artist: string
  album: string
  duration_s: number | null
  source: string
  offline: boolean
  has_art: boolean
}

export interface Playlist {
  id: string
  name: string
  n: number
  created_at: number
  updated_at: number
}

export interface Facet {
  value: string
  n: number
}

export interface OnlineResult {
  provider: string
  item_id: string
  title: string
  artist: string
  album: string
  duration_s: number | null
  page_url: string
  license: string
  license_url: string
  downloadable: boolean
  streamable: boolean
  open_only: boolean
  size: number | null
  score: number
}

export interface DownloadJob {
  id: string
  title: string
  artist: string
  provider: string
  license: string
  state: 'queued' | 'downloading' | 'verifying' | 'done' | 'error' | 'cancelled'
  bytes: number
  total: number | null
  progress: number | null
  error: string
  track_id: string
  started_at: number
}

export interface Provider {
  name: string
  label: string
  kind: 'library' | 'catalogue' | 'streaming'
  online: boolean
  can_download: boolean
  notes: string
}

export interface MusicSettings {
  online_enabled: boolean
  downloads_enabled: boolean
  download_folder: string
  max_download_mb: number
  monitor_enabled: boolean
  media_keys_enabled: boolean
  providers: Provider[]
  music_folders: string[]
  media_keys: { supported: boolean; running: boolean; registered?: string[]; held_by_another_app?: string[] }
}

/** 3:07, or 1:02:03 for an hour or more. */
export function clock(seconds: number | null | undefined): string {
  if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return '–:––'
  const s = Math.floor(seconds)
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const ss = String(s % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${ss}` : `${m}:${ss}`
}

/** off → all → one → off (the order most players use). */
export function nextRepeat(r: Repeat): Repeat {
  return r === 'off' ? 'all' : r === 'all' ? 'one' : 'off'
}

/** Where a track comes from, for the source badge. Labels are English keys for L(). */
export function sourceBadge(source: string, offline: boolean): { label: string; tone: 'teal' | 'indigo' | 'muted' } {
  if (source === 'download') return { label: 'Downloaded · offline', tone: 'teal' }
  if (offline || source === 'local') return { label: 'On this device', tone: 'teal' }
  if (source === 'internet_archive') return { label: 'Internet Archive · online', tone: 'indigo' }
  if (source === 'youtube') return { label: 'YouTube · online', tone: 'indigo' }
  return { label: 'Online', tone: 'muted' }
}

/** A copy of the list with one item moved (for queue and playlist reordering in the page). */
export function moveItem<T>(items: readonly T[], from: number, to: number): T[] {
  const out = items.slice()
  if (from < 0 || from >= out.length || to < 0 || to >= out.length) return out
  const [x] = out.splice(from, 1)
  out.splice(to, 0, x)
  return out
}

/** Progress of a download as a whole percent, or null while the size is unknown. */
export function downloadPercent(j: Pick<DownloadJob, 'bytes' | 'total' | 'state'>): number | null {
  if (j.state === 'done') return 100
  if (!j.total) return null
  return Math.max(0, Math.min(100, Math.round((j.bytes / j.total) * 100)))
}

/** The playback position to show: the slider while it is dragged, else the player's. */
export function shownPosition(player: number, dragging: number | null, duration: number | null): number {
  const p = dragging ?? player
  return duration ? Math.min(Math.max(0, p), duration) : Math.max(0, p)
}

export const LANGUAGE_LABEL: Record<string, string> = { te: 'Telugu', hi: 'Hindi', en: 'English', ta: 'Tamil' }

export function musicSocketUrl(loc: Pick<Location, 'protocol' | 'host'>): string {
  return `${loc.protocol === 'https:' ? 'wss' : 'ws'}://${loc.host}/ws/music`
}
