import { useEffect, useState } from 'react'
import { api, runTool, type MediaStatus, type ToolResult } from './api'
import { useT } from './i18n'

/** KOCHERLA's own music player: what is playing, and its buttons. Used by the player bar and Home. */
export function useMedia() {
  const L = useT()
  const [s, setS] = useState<MediaStatus | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    let stopped = false
    let timer: ReturnType<typeof setTimeout>
    const poll = async () => {
      let on = false
      try {
        const st = await api.get<MediaStatus>('/api/media/status')
        on = st.state === 'playing' || st.state === 'paused'
        if (!stopped) setS(st)
      } catch {
        /* the service is restarting */
      }
      // fast while music is on (progress bar), slower otherwise (music started by voice still shows up)
      if (!stopped) timer = setTimeout(poll, on ? 1000 : 3000)
    }
    void poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [])

  /** Run an action for the player and show what is playing then. Null: the service could not be reached. */
  const run = async (request: () => Promise<ToolResult>): Promise<ToolResult | null> => {
    setBusy(true)
    setErr(null)
    try {
      const r = await request()
      if (r.status === 'error') setErr(r.error ?? L('That did not work.'))
      setS(await api.get<MediaStatus>('/api/media/status'))
      return r
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
      return null
    } finally {
      setBusy(false)
    }
  }
  const control = (action: string) => run(() => runTool('media_control', { action }))

  const active = (s?.state === 'playing' || s?.state === 'paused') && !!s.track
  return { s, active, busy, err, control, run }
}
