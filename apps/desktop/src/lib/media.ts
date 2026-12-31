import { useEffect, useState } from 'react'
import { api, runTool, type MediaStatus } from './api'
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

  const control = async (action: string) => {
    setBusy(true)
    setErr(null)
    try {
      const r = await runTool('media_control', { action })
      if (r.status === 'error') setErr(r.error ?? L('That did not work.'))
      setS(await api.get<MediaStatus>('/api/media/status'))
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  const active = (s?.state === 'playing' || s?.state === 'paused') && !!s.track
  return { s, active, busy, err, control }
}
