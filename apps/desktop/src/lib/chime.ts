// The "I'm listening" sound played when the wake phrase is heard: a short robotic chirp,
// synthesised with the Web Audio API (no sound file, nothing licensed). Three quick square-wave
// blips step up in pitch, a metallic ring modulation and a bit-crush give them a digital voice,
// and a short rising servo glide ends it, about 0.45 s in all.

let ctx: AudioContext | null = null

function context(): AudioContext | null {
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

export function playWakeChime(volume = 0.16) {
  const ac = context()
  if (!ac) return
  const t = ac.currentTime + 0.01

  const master = ac.createGain()
  master.gain.value = volume
  // Band-pass keeps it small and electronic rather than harsh.
  const band = ac.createBiquadFilter()
  band.type = 'bandpass'
  band.frequency.value = 1800
  band.Q.value = 0.9
  master.connect(band).connect(ac.destination)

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
}
