import { useCallback, useEffect, useRef, useState } from 'react'
import { api, ApiError, CHANGED } from './api'

/**
 * KOCHERLA's own data for a page: read again every `ms`, when the window is looked at, and right after
 * this page changed something. `denied`: a paired device without the permission for it (or no `path`).
 */
export function useLocal<T>(path: string, ms: number) {
  const [data, setData] = useState<T | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [denied, setDenied] = useState(!path)
  const newest = useRef(0) // an answer that arrives after a newer one is dropped

  const load = useCallback(async () => {
    const n = ++newest.current
    try {
      const d = await api.get<T>(path)
      if (n !== newest.current) return
      setData(d)
      setErr(null)
    } catch (e) {
      if (n !== newest.current) return
      if (e instanceof ApiError && e.status === 403) setDenied(true)
      else setErr(e instanceof Error ? e.message : String(e))
    }
  }, [path])

  useEffect(() => {
    if (denied) return
    const now = () => void load()
    now()
    const timer = setInterval(() => document.hidden || now(), ms)
    let soon: ReturnType<typeof setTimeout>
    const changed = () => {
      clearTimeout(soon) // several changes in a row: read once, after the last
      soon = setTimeout(now, 60)
    }
    window.addEventListener('focus', now)
    window.addEventListener(CHANGED, changed)
    return () => {
      clearInterval(timer)
      clearTimeout(soon)
      window.removeEventListener('focus', now)
      window.removeEventListener(CHANGED, changed)
    }
  }, [load, ms, denied])

  return { data, err, denied, load, setErr }
}
export type Local<T> = ReturnType<typeof useLocal<T>>
