// Thin fetch wrapper for the local KOCHERLA API (same origin, or Vite proxy in dev).

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const res = await fetch(path, {
    method,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) throw new ApiError(res.status, data?.detail ?? data?.error ?? res.statusText)
  return data as T
}

export const api = {
  get: <T>(p: string) => request<T>('GET', p),
  post: <T>(p: string, b?: unknown) => request<T>('POST', p, b ?? {}),
  put: <T>(p: string, b: unknown) => request<T>('PUT', p, b),
  patch: <T>(p: string, b: unknown) => request<T>('PATCH', p, b),
  del: <T>(p: string) => request<T>('DELETE', p),
}

export interface ProviderHealth {
  provider: string
  available: boolean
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
  kind: 'stt' | 'tts'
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
}

export interface Contact {
  id: string
  name: string
  aliases: string // other names, comma-separated ("అమ్మ, Mom")
  phone: string // digits with the country code, e.g. 919876543210
  created_at: number
  updated_at: number
}

export const fmtBytes =(n: number | null | undefined) =>
  n == null ? '—' : n > 1e9 ? `${(n / 1e9).toFixed(2)} GB` : `${(n / 1e6).toFixed(0)} MB`

export const fmtTime = (ts: number) => new Date(ts * 1000).toLocaleString()
