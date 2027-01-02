// The "I'm listening" sound played when the wake phrase is heard: a short robotic chirp,
// synthesised with the Web Audio API (no sound file, nothing licensed). Three quick square-wave
// blips step up in pitch, a metallic ring modulation and a bit-crush give them a digital voice,
// and a short rising servo glide ends it, about 0.45 s in all.

let ctx: AudioContext | null = null

/** The page's one sound output, also for the sound effects (sfx.ts). */
export function context(): AudioContext | null {
  try {
    ctx ??= new AudioContext()
    if (ctx.state === 'suspended') void ctx.resume()
    return ctx
  } catch {
    return null
  }
}

/** A staircase curve: quantises the signal to a few levels, like a low-bit sound chip. */
function crusher(ac: AudioContext, steps = 12): WaveShaperNode {
  const n = 1024
  const curve = new Float32Array(n)
  for (let i = 0; i < n; i++) {
    const x = (i / (n - 1)) * 2 - 1
    curve[i] = Math.round(x * steps) / steps
  }
  const ws = ac.createWaveShaper()
  ws.curve = curve
  return ws
}

function blip(ac: AudioContext, out: AudioNode, freq: number, at: number, len: number, glideTo?: number) {
  const o = ac.createOscillator()
  const env = ac.createGain()
  o.type = 'square'
  o.frequency.setValueAtTime(freq, at)
  if (glideTo) o.frequency.exponentialRampToValueAtTime(glideTo, at + len)
  env.gain.setValueAtTime(0.0001, at)
  env.gain.exponentialRampToValueAtTime(1, at + 0.006)
  env.gain.setValueAtTime(1, at + len * 0.7)
  env.gain.exponentialRampToValueAtTime(0.0001, at + len)
  o.connect(env).connect(out)
  o.start(at)
  o.stop(at + len + 0.02)
}

// The user's own wake sound, if they put one in <data_dir>/sounds/wake.mp3 (served by
// /api/sounds/wake, never shipped with the app). Loaded ahead of time so it plays at once; looked
// for again every minute, so a newly added file is picked up without a restart.
// Everything the wake sound plays goes through one analyser, so the overlay can move the orb and
// the bars with the sound itself (wakeBands), in step to the frame.
let analyser: AnalyserNode | null = null
let freq: Uint8Array<ArrayBuffer> | null = null
let playingUntil = 0 // performance.now() when the current wake sound ends

function tap(ac: AudioContext): AudioNode {
  if (!analyser) {
    analyser = ac.createAnalyser()
    analyser.fftSize = 512
    analyser.smoothingTimeConstant = 0.55
    analyser.connect(ac.destination)
    freq = new Uint8Array(analyser.frequencyBinCount)
  }
  return analyser
}

/** n loudness bands (0..1, low to high pitch) of the wake sound playing now; null when none is. */
export function wakeBands(n: number): number[] | null {
  if (!analyser || !freq || performance.now() > playingUntil) return null
  analyser.getByteFrequencyData(freq)
  const top = Math.floor(freq.length * 0.6) // ~13 kHz: little above that in UI sounds
  const out: number[] = []
  for (let i = 0; i < n; i++) {
    // log-spaced bands, so the low end is not one bar
    const a = Math.max(1, Math.floor(Math.pow(top, i / n)))
    const b = Math.max(a + 1, Math.floor(Math.pow(top, (i + 1) / n)))
    let m = 0
    for (let j = a; j < b; j++) m = Math.max(m, freq[j])
    out.push(m / 255)
  }
  return out
}

const CUSTOM_MAX_S = 2.5 // an intro of 2-2.5 s plays whole; a longer file fades out here
let custom: AudioBuffer | null = null
let lookedAt = 0

async function loadCustom(): Promise<void> {
  const ac = context()
  if (!ac || Date.now() - lookedAt < 60_000) return
  lookedAt = Date.now()
  try {
    const res = await fetch('/api/sounds/wake', { cache: 'no-store' })
    custom = res.ok ? await ac.decodeAudioData(await res.arrayBuffer()) : null
  } catch {
    custom = null
  }
}

export function preloadWakeSound() {
  void loadCustom()
}

function playCustom(ac: AudioContext, buf: AudioBuffer, volume: number) {
  const t = ac.currentTime + 0.01
  const len = Math.min(CUSTOM_MAX_S, buf.duration)
  const src = ac.createBufferSource()
  src.buffer = buf
  const g = ac.createGain()
  g.gain.setValueAtTime(volume, t)
  g.gain.setValueAtTime(volume, t + Math.max(0, len - 0.15))
  g.gain.linearRampToValueAtTime(0.0001, t + len) // fade out instead of a hard cut at 2 s
  src.connect(g).connect(tap(ac))
  src.start(t, 0, len)
  return len
}

/** Plays the wake sound; returns how long it lasts in seconds (0 if no audio is possible). */
export function playWakeChime(volume = 0.16): number {
  const ac = context()
  if (!ac) return 0
  void loadCustom() // refresh for next time
  const secs = custom ? playCustom(ac, custom, 0.8) : robot(ac, volume)
  playingUntil = performance.now() + secs * 1000 + 30
  return secs
}

function robot(ac: AudioContext, volume: number): number {
  const t = ac.currentTime + 0.01

  const master = ac.createGain()
  master.gain.value = volume
  // Band-pass keeps it small and electronic rather than harsh.
  const band = ac.createBiquadFilter()
  band.type = 'bandpass'
  band.frequency.value = 1800
  band.Q.value = 0.9
  master.connect(band).connect(tap(ac))

  // Ring modulation: the voice is multiplied by a 70 Hz sine, the classic metallic robot timbre.
  const ring = ac.createGain()
  ring.gain.value = 0
  const mod = ac.createOscillator()
  mod.frequency.value = 70
  const depth = ac.createGain()
  depth.gain.value = 1
  mod.connect(depth).connect(ring.gain)
  mod.start(t)
  mod.stop(t + 0.6)

  const voice = ac.createGain()
  voice.gain.value = 0.9
  voice.connect(crusher(ac)).connect(ring).connect(master)
  // A little of the dry signal keeps the pitch clear under the ring modulation.
  const dry = ac.createGain()
  dry.gain.value = 0.35
  voice.connect(dry).connect(master)

  blip(ac, voice, 660, t, 0.06) // bee
  blip(ac, voice, 990, t + 0.08, 0.06) // dee
  blip(ac, voice, 1320, t + 0.16, 0.07) // dee
  blip(ac, voice, 520, t + 0.27, 0.16, 1560) // servo glide up
  return 0.45
}
