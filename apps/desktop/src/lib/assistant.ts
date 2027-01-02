// One conversation with KOCHERLA over the voice socket. The Voice Assistant page and the composer on
// Home both show it; App.tsx keeps it while you go from one to the other.
import { useCallback, useEffect, useRef, useState } from 'react'
import type { EmailDraft } from '../components/EmailCard'
import { api, CHANGED, type AttachedFile, type ModelInfo, type Status } from './api'
import { playWakeChime, preloadWakeSound } from './chime'
import { useT } from './i18n'
import { inApp, VoiceClient, type VoiceEvent, type VoiceState } from './voice'

// Load the user's own wake sound (if any) before the first "Hey Kocherla".
preloadWakeSound()

export interface Line {
  id: number
  role: 'user' | 'assistant' | 'system'
  text: string
  lang?: string
  done?: boolean // the reply is complete
  links?: Link[]
  email?: EmailDraft // a draft KOCHERLA wrote; shown as an editable card
}

export interface Link {
  title: string
  source: string
  url: string
}

export interface Pending {
  action_id: string
  summary: string
  risk: string
}

/** Headlines, search results or the web page of an action, shown as links under the reply (https only). */
function linksOf(r: { status: string; tool?: string; result?: Record<string, unknown> }): Link[] | null {
  if (r.status !== 'ok' || !r.result) return null
  const raw = (r.tool === 'news' ? r.result.items : r.tool === 'web_search' || r.tool === 'github_search' ? r.result.results : r.tool === 'web_read' || r.tool === 'web_list' ? [{ ...r.result, source: r.result.site }] : null) as
    | { title: string; source: string; url: string }[]
    | null
  const links = (raw ?? []).filter((x) => /^https:\/\//.test(x.url)).map(({ title, source, url }) => ({ title, source, url }))
  return links.length ? links.slice(0, 5) : null
}

let lineId = 0
let picked = '' // the model chosen here, kept while the window is open

/**
 * `onPage`: the Voice Assistant page is open, not Home. Both connect at once, so that an alarm is spoken; the
 * microphone stays off until it is turned on.
 */
export function useAssistant({ onPage, status, onStatusChange }: { onPage: boolean; status: Status | null; onStatusChange: () => void }) {
  const [state, setState] = useState<VoiceState>('off')
  const [awake, setAwake] = useState(false) // called by name: it listens on until "take rest"
  const [connected, setConnected] = useState(false)
  const [level, setLevel] = useState(0)
  const [micOn, setMicOn] = useState(false)
  const [lines, setLines] = useState<Line[]>([])
  const [notices, setNotices] = useState<string[]>([])
  const [pending, setPending] = useState<Pending | null>(null)
  const [wake, setWake] = useState(true)
  const [language, setLanguage] = useState('auto')
  const [models, setModels] = useState<ModelInfo[]>([])
  const [model, showModel] = useState(picked)
  const [speed, setSpeed] = useState(1)
  const [error, setError] = useState<string | null>(null)
  const [file, setFile] = useState<AttachedFile | null>(null) // attached on Home, for the next question asked there
  const [connLost, setConnLost] = useState(false)
  const [connTick, setConnTick] = useState(0)
  const client = useRef<VoiceClient | null>(null)
  const pendingLinks = useRef<Link[] | null>(null)
  const was = useRef<VoiceState>('off')
  const oneQuestion = useRef(false) // the microphone goes off again when the conversation is over
  const starting = useRef(false)
  const showLevel = useRef(onPage) // only the voice ring needs the loudness, 30 times a second
  useEffect(() => {
    showLevel.current = onPage
  }, [onPage])
  const L = useT()
  const Lr = useRef(L) // the voice event handler is created once; it reads the current language here
  useEffect(() => {
    Lr.current = L
  }, [L])

  const push = (l: Omit<Line, 'id'>) => setLines((ls) => [...ls.slice(-60), { ...l, id: ++lineId }])
  const appendAssistant = (delta: string) =>
    setLines((ls) => {
      const last = ls[ls.length - 1]
      if (last?.role === 'assistant' && !last.done) return [...ls.slice(0, -1), { ...last, text: last.text + delta }]
      return [...ls, { id: ++lineId, role: 'assistant', text: delta }]
    })

  const micOff = useCallback(() => {
    oneQuestion.current = false
    client.current?.stopMic()
  }, [])

  const onEvent = useCallback(
    (e: VoiceEvent) => {
      switch (e.type) {
        case 'state': {
          const now = e.state as VoiceState
          if (now === 'idle' && was.current !== 'idle' && oneQuestion.current) micOff()
          was.current = now
          setState(now)
          setAwake(!!e.awake)
          break
        }
        case 'transcript':
          if (e.file) setFile(null) // it went along with this question
          push({ role: 'user', text: e.file ? `${e.text} (${e.file})` : (e.text as string), lang: e.response_language as string })
          break
        case 'assistant_delta':
          appendAssistant(e.text as string)
          break
        case 'assistant_done': {
          // read the ref here, not in the updater: React may run an updater twice
          const links = pendingLinks.current ?? undefined
          pendingLinks.current = null
          setLines((ls) => {
            const last = ls[ls.length - 1]
            if (last?.role !== 'assistant') return ls
            return [...ls.slice(0, -1), { ...last, done: true, links }]
          })
          break
        }
        case 'wake': {
          const secs = playWakeChime()
          client.current?.holdPlayback(secs)
          if (e.ack === 'sound') setTimeout(() => client.current?.soundDone(), secs * 1000)
          push({ role: 'system', text: Lr.current('Wake phrase detected (“{heard}”)', { heard: String(e.heard) }) })
          break
        }
        case 'greeting':
          push({ role: 'assistant', text: String(e.text) })
          break
        case 'email_draft':
          // the spoken reply that follows is appended to this line, above the card
          push({ role: 'assistant', text: '', email: { to: e.to as string, name: e.name as string, subject: e.subject as string, body: e.body as string } })
          break
        case 'confirm_required':
          setPending({ action_id: e.action_id as string, summary: e.summary as string, risk: e.risk as string })
          break
        case 'tool': {
          const r = e.result as { status: string; tool?: string; result?: Record<string, unknown> }
          if (r.status !== 'needs_confirmation') setPending(null)
          pendingLinks.current = linksOf(r)
          window.dispatchEvent(new Event(CHANGED)) // it may have added a task or an alarm
          break
        }
        case 'memory_saved':
          push({ role: 'system', text: Lr.current('Saved to memory: {text}', { text: (e.memory as { text: string }).text }) })
          break
        case 'notice':
          if (e.key === 'phone_note' || e.key === 'alert') {
            push({ role: 'assistant', text: e.message as string, done: true }) // new on the phone; "Battery at 15 percent"
            break
          }
          setNotices((n) => [...n.slice(-4), e.message as string])
          break
        case 'interrupted':
          push({ role: 'system', text: e.reason === 'barge_in' ? Lr.current('Interrupted by your voice') : Lr.current('Stopped') })
          break
        case 'error':
          setError(`${e.where}: ${e.message}`)
          break
        case 'disconnected':
          if (oneQuestion.current) micOff()
          was.current = 'off'
          setState('off')
          setAwake(false)
          setConnected(false)
          setConnLost(true)
          setPending(null)
          break
        case 'connected':
          was.current = 'idle'
          setConnLost(false)
          setConnected(true)
          setState('idle')
          setConnTick((n) => n + 1) // re-send settings to the new server session
          break
      }
    },
    [micOff],
  )

  useEffect(() => {
    // Sound Sense listens in the overlay's window, which is always there; in a browser it listens here
    const c = new VoiceClient({ onEvent, onLevel: (v) => showLevel.current && setLevel(v), onMicChange: setMicOn, hearsRoom: !inApp })
    client.current = c
    api.get<ModelInfo[]>('/api/models').then((ms) => setModels(ms.filter((m) => !m.id.includes('embed')))).catch(() => {})
    return () => c.close()
  }, [onEvent])
  useEffect(() => {
    // it keeps retrying by itself; Home says so only when a connection was lost
    client.current?.connect().catch(() => onPage && setConnLost(true))
  }, [onPage])

  useEffect(() => {
    if (!status) return
    const excluded = status.voice_excluded_models?.includes(model.split('/').slice(1).join('/'))
    if (!model || excluded) showModel(`${status.default_provider}/${status.default_model}`)
  }, [status, model])
  const setModel = (m: string) => {
    picked = m
    showModel(m)
  }

  const pushConfig = () => {
    const [provider, ...rest] = model.split('/')
    client.current?.configure({
      wake_enabled: wake,
      wake_sound: true, // the page plays the wake intro (or chirp) in place of a spoken acknowledgement
      language,
      speed,
      provider: provider || 'auto',
      model: rest.join('/') || null,
    })
  }
  useEffect(() => {
    if (client.current?.connected) pushConfig()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wake, language, speed, model, connTick])

  /**
   * The microphone on or off. `once` (Home): it listens at once, without the wake phrase, and goes off
   * by itself when the conversation is over. Otherwise it stays on until it is turned off.
   */
  const toggleMic = async (once: boolean) => {
    const c = client.current!
    setError(null)
    if (c.micOn) {
      c.interrupt()
      micOff()
      return
    }
    if (starting.current) return
    starting.current = true
    try {
      await c.startMic()
      pushConfig()
      oneQuestion.current = once
      if (once) c.send({ type: 'listen', ...(file && { file }) })
      onStatusChange()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      starting.current = false
    }
  }

  const ask = async (text: string, about?: AttachedFile | null) => {
    setError(null)
    try {
      await client.current!.connect()
      pushConfig()
      client.current!.sendText(text, about)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }

  const answer = (approve: boolean) => {
    if (!pending) return
    client.current?.send({ type: 'confirm', action_id: pending.action_id, approve })
    if (!approve) setPending(null)
  }

  const startOver = () => {
    client.current?.send({ type: 'new_conversation' })
    setLines([])
  }

  /** What to show: without the microphone, KOCHERLA is busy with a typed question or not listening at all. */
  const view: VoiceState = micOn || state === 'thinking' || state === 'speaking' ? state : 'off'

  return {
    client, state, view, awake, connected, connLost, micOn, level, lines, notices, pending, error,
    // models that read their reasoning aloud are not offered for voice
    models: models.filter((m) => !status?.voice_excluded_models?.includes(m.id)),
    model, setModel, wake, setWake, language, setLanguage, speed, setSpeed,
    file, setFile, toggleMic, ask, answer, startOver, setError,
    closeEmail: (id: number) => setLines((ls) => ls.map((l) => (l.id === id ? { ...l, email: undefined } : l))),
  }
}

export type Talk = ReturnType<typeof useAssistant>
