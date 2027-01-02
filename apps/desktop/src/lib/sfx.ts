// KOCHERLA's sound effects: the user's own files in <data folder>/sounds (backend/effects.py), never shipped with the
// app. A moment without a file is silent, except an alarm or reminder, which beeps. The sound of the opening is played
// by the desktop app itself (src-tauri/src/main.rs), before this page is there.
import { api } from './api'
import { context } from './chime'

export type Effect = 'alarm' | 'reminder' | 'notify' | 'done' | 'error' | 'rest' | 'click'
export interface Sounds {
  on: boolean
  files: Record<string, string> // name -> a mark that changes when the file does
  folder: string
}
interface Playing {
  voice: number // after so many seconds KOCHERLA's voice may begin: the sound is nearly over
  stop: () => void
}

const EFFECTS: Effect[] = ['alarm', 'reminder', 'notify', 'done', 'error', 'rest', 'click']
const ALARM = { times: 3, every: 0.95 }
const VOICE: Partial<Record<Effect, number>> = { reminder: 0.7, notify: 0.6, done: 0.5, error: 0.4 } // the rest of it is quiet
const LONGEST_S = 4 // a longer file fades out here
const AGAIN_MS = 60_000 // a new file is noticed without a restart
const SILENT: Playing = { voice: 0, stop: () => {} }

const ready = new Map<Effect, { mark: string; sound: AudioBuffer }>()
let on = true
let lookedAt = -Infinity

async function load(): Promise<void> {
  const ac = context()
  if (!ac || performance.now() - lookedAt < AGAIN_MS) return
  lookedAt = performance.now()
  try {
    const now = await api.get<Sounds>('/api/sounds')
    on = now.on
    await Promise.all(
      EFFECTS.map(async (name) => {
        const mark = now.files[name]
        if (!mark) return void ready.delete(name)
        if (ready.get(name)?.mark === mark) return
        const res = await fetch(`/api/sounds/${name}`, { cache: 'no-store' })
        if (res.ok) ready.set(name, { mark, sound: await ac.decodeAudioData(await res.arrayBuffer()) })
      }),
    )
  } catch {
    lookedAt = -Infinity // the service is starting, or a file is no sound: look again at the next one
  }
}
void load()

const windows = new BroadcastChannel('kocherla-sounds') // the pill and card are a window of their own
windows.onmessage = (e) => (on = e.data === true)

/** The switch in Settings was moved. */
export function soundsSwitched(to: boolean) {
  on = to
  windows.postMessage(to)
}

/** `plain`: only the beeps of an alarm or reminder, because the sounds are off. */
export function playEffect(name: Effect, plain = !on): Playing {
  const ac = context()
  if (!ac) return SILENT
  void load() // for the next time
  const sound = plain ? undefined : ready.get(name)?.sound
  const rings = name === 'alarm' || name === 'reminder'
  if (!sound && !rings) return SILENT
  const out = ac.createGain()
  out.connect(ac.destination)
  const start = ac.currentTime + 0.01
  let voice: number
  if (sound) {
    const secs = Math.min(LONGEST_S, sound.duration)
    const times = name === 'alarm' ? ALARM.times : 1
    const every = Math.max(ALARM.every, secs + 0.1)
    for (let i = 0; i < times; i++) {
      const src = ac.createBufferSource()
      const fade = ac.createGain()
      const at = start + i * every
      src.buffer = sound
      fade.gain.setValueAtTime(1, at + secs - 0.05)
      fade.gain.linearRampToValueAtTime(0.0001, at + secs)
      src.connect(fade).connect(out)
      src.start(at, 0, secs)
    }
    voice = name === 'alarm' ? (times - 1) * every + secs : Math.min(secs, VOICE[name] ?? 0)
  } else voice = beeps(ac, out, start)
  return {
    voice,
    stop: () => {
      out.gain.setValueAtTime(1, ac.currentTime)
      out.gain.linearRampToValueAtTime(0, ac.currentTime + 0.03)
    },
  }
}

/** A press in the app: the day and night switch, the microphone, send. */
export function click() {
  if (on) playEffect('click')
}

/** Three soft beeps, no file needed. */
function beeps(ac: AudioContext, out: AudioNode, start: number): number {
  for (const at of [start, start + 0.45, start + 0.9]) {
    const o = ac.createOscillator()
    const g = ac.createGain()
    o.frequency.value = 880
    g.gain.setValueAtTime(0.0001, at)
    g.gain.exponentialRampToValueAtTime(0.25, at + 0.03)
    g.gain.exponentialRampToValueAtTime(0.0001, at + 0.35)
    o.connect(g).connect(out)
    o.start(at)
    o.stop(at + 0.4)
  }
  return 1.3
}
