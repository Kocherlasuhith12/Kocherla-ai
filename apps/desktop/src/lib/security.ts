// What /api/security returns (backend/api/security_api.py). For this computer only: paired devices get a 403.
import { useCallback, useEffect, useState } from 'react'
import { api, ApiError } from './api'

export interface SecurityEvent {
  id: number
  ts: number
  last_ts: number
  kind: string
  severity: 'info' | 'notice' | 'warning'
  count: number
  seen: boolean
  text: string
}

export interface SecurityStatus {
  level: 'ok' | 'attention' | 'stopped'
  stopped: { at: number; by: string } | null
  show_alerts: boolean
  unseen: SecurityEvent[]
  connected: number
}

export interface OpenSession {
  id: string
  kind: 'voice' | 'phone' | 'music' | 'page'
  since: number
  address: string
}

export type DevicePermission = 'voice' | 'actions' | 'data' | 'settings'

export interface SecurityDevice {
  id: string
  name: string
  kind: 'browser' | 'android_app'
  connected: boolean
  blocked: boolean
  permissions: Record<DevicePermission, boolean>
  paired_at: number
  last_seen: number
  address: string
  sessions: OpenSession[]
}

export type Mode = 'allow' | 'ask' | 'block'

export interface Policies {
  show_alerts: boolean
  speak_alerts: boolean
  watch_sensors: boolean
  remove_unused_days: number
}

export interface SecurityOverview {
  level: SecurityStatus['level']
  stopped: SecurityStatus['stopped']
  watching_since: number | null
  checks: { id: string; ok: boolean; values: Record<string, number | boolean> }[]
  devices: SecurityDevice[]
  local_sessions: OpenSession[]
  events: SecurityEvent[]
  history: { id: number; ts: number; name: string; kind: string; event: string; detail: string }[]
  categories: { id: string; name: string; mode: Mode }[]
  policies: Policies
  unused_choices: number[]
  sensors_now: { sensor: string; app: string }[]
  credentials: { id: string; name: string; state: 'none' | 'encrypted' | 'plain' | 'unreadable' }[]
}

/** The light status, every few seconds. `available` is false on a paired device: the page belongs to the PC. */
export function useSecurityStatus() {
  const [status, setStatus] = useState<SecurityStatus | null>(null)
  const [available, setAvailable] = useState(true)
  const refresh = useCallback(async () => {
    try {
      setStatus(await api.get<SecurityStatus>('/api/security/status'))
    } catch (e) {
      // otherwise the service is restarting: keep what is known and try again
      if (e instanceof ApiError && e.status === 403) setAvailable(false)
    }
  }, [])
  useEffect(() => {
    if (!available) return
    void refresh()
    const id = setInterval(() => void refresh(), 5000)
    return () => clearInterval(id)
  }, [available, refresh])
  return { status, available, refresh }
}
