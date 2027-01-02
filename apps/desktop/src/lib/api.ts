// Thin fetch wrapper for the local KOCHERLA API (same origin, or Vite proxy in dev).

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

/** Sent on `window` after this page changed something that the menu or Home shows, so that they follow at once. */
export const CHANGED = 'kocherla:changed'
const CHANGES = /^\/api\/(tasks|reminders|tools|spotify|privacy|music\/settings)/

async function request<T>(method: string, path: string, body?: unknown, name?: string): Promise<T> {
  const file = body instanceof Blob
  const res = await fetch(path, {
    method,
    headers: file
      ? { 'Content-Type': 'application/octet-stream', 'X-File-Name': encodeURIComponent(name ?? '') }
      : body !== undefined
        ? { 'Content-Type': 'application/json' }
        : undefined,
    body: file ? body : body !== undefined ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) throw new ApiError(res.status, data?.detail ?? data?.error ?? res.statusText)
  if (method !== 'GET' && CHANGES.test(path)) window.dispatchEvent(new Event(CHANGED))
  return data as T
}

export const api = {
  get: <T>(p: string) => request<T>('GET', p),
  post: <T>(p: string, b?: unknown) => request<T>('POST', p, b ?? {}),
  put: <T>(p: string, b: unknown) => request<T>('PUT', p, b),
  patch: <T>(p: string, b: unknown) => request<T>('PATCH', p, b),
  del: <T>(p: string) => request<T>('DELETE', p),
}

/** The text of a file for the next question. `cut`: the file goes on after it. */
export interface AttachedFile {
  name: string
  text: string
  cut: boolean
}
export const MAX_FILE_MB = 20
/** Reads a file on the PC that runs KOCHERLA, which keeps nothing of it. */
export function readFile(f: File, lang: string): Promise<AttachedFile> {
  if (f.size > MAX_FILE_MB * 1024 * 1024) return Promise.reject(new ApiError(413, 'the file is too large'))
  return request<AttachedFile>('POST', `/api/attachments?lang=${lang}`, f, f.name)
}

export interface ProviderHealth {
  provider: string
  available: boolean
  starting?: boolean // KOCHERLA is loading the model; it answers in a moment
  detail: string
  version: string | null
}

export interface ProviderInfo {
  name: string
  capabilities: Record<string, unknown> & { notes: string; platforms: string[] }
  health: ProviderHealth
}

export interface ModelInfo {
  id: string
  provider: string
  family: string | null
  parameters: string | null
  quantization: string | null
  size_bytes: number | null
  loaded: boolean
}

export interface SpeechModel {
  id: string
  kind: 'stt' | 'tts' | 'sound'
  languages: string[]
  size_mb: number
  license: string
  redistributable: boolean
  notes: string
  installed: boolean
  /** 'download' = one-click verified download; 'convert' = installed with a script (see notes) */
  install: 'download' | 'convert'
  job: { status: string; progress: number; error: string | null } | null
}

export interface Status {
  providers: ProviderHealth[]
  default_provider: string
  default_model: string
  voice_excluded_models: string[]
  speech: {
    stt_model: string
    stt_installed: boolean
    wake_model_installed: boolean
    stt_loaded: string[]
    voices: { id: string; languages: string[]; license: string }[]
  }
  memory_enabled: boolean
  /** the computer has an internet connection (Windows says so) */
  internet?: boolean
  data_dir: string
}

export interface Memory {
  id: string
  text: string
  category: 'fact' | 'preference'
  source: string
  language: string | null
  created_at: number
  updated_at: number
}

export interface Task {
  id: string
  text: string
  done: number // 0 or 1 (SQLite)
  created_at: number
  done_at: number | null
  started_at: number | null // an open task that has it is in progress
}

export interface Contact {
  id: string
  name: string
  aliases: string // other names, comma-separated ("అమ్మ, Mom")
  phone: string // digits with the country code, e.g. 919876543210 ('' when only an email is saved)
  email?: string // for email drafts
  created_at: number
  updated_at: number
}

export interface Reminder {
  id: string
  text: string
  due_at: number
  created_at: number
  fired: number // 0 or 1
  kind: ReminderKind | null // null: saved before kinds existed (a reminder)
}

export type ReminderKind = 'alarm' | 'timer' | 'reminder'

export const kindName = (k: ReminderKind, L: (s: string) => string) =>
  k === 'alarm' ? L('Alarm') : k === 'timer' ? L('Timer') : L('Reminder')

export interface Note {
  id: string
  title: string
  body: string
  created_at: number
  updated_at: number | null
}

export type RoutineStep =
  | { say: Partial<Record<'en' | 'te' | 'hi', string>> }
  | { tool: string; args: Record<string, unknown>; optional?: boolean }

export interface Routine {
  id: string
  name: string
  enabled: boolean
  triggers: string[]
  steps: RoutineStep[]
}

export interface ParamSchema {
  type: 'string' | 'number' | 'integer' | 'boolean'
  enum?: string[]
  minimum?: number
  maximum?: number
  maxLength?: number
}

export interface ToolInfo {
  name: string
  description: string
  params: Record<string, ParamSchema>
  required: string[]
  requires_confirmation: boolean
  risk: string
  category: string
}

/** The page runs on the computer itself, not on a paired tablet or phone. */
export const onThisPc = ['127.0.0.1', 'localhost'].includes(location.hostname)

/** What the action engine returns for /api/tools/request and /api/tools/confirm. */
export interface ToolResult {
  status: 'ok' | 'unverified' | 'error' | 'needs_confirmation' | 'declined'
  tool?: string
  error?: string
  code?: string
  result?: Record<string, unknown>
  verification?: string
  action_id?: string
  summary?: string
  risk?: string
}

export const runTool = (tool: string, args: Record<string, unknown> = {}) => api.post<ToolResult>('/api/tools/request', { tool, args })

export interface MediaStatus {
  state: 'stopped' | 'playing' | 'paused' | 'error'
  track: {
    path?: string
    title: string
    artist: string
    album: string
    duration_s: number | null
    id?: string
    source?: string
    license?: string
    offline?: boolean
  } | null
  index: number
  queue_length: number
  position_s: number
  error: string
}

export const fmtBytes =(n: number | null | undefined) =>
  n == null ? '—' : n > 1e9 ? `${(n / 1e9).toFixed(2)} GB` : `${(n / 1e6).toFixed(0)} MB`

export const fmtTime = (ts: number) => new Date(ts * 1000).toLocaleString()
