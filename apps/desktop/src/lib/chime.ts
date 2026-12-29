// The "I'm listening" chime played when the wake phrase is heard. It is synthesised with the Web
// Audio API (no sound file, nothing licensed): two soft bell partials rising a fifth, a quiet
// shimmer an octave up, and a short echo tail, about 0.7 s in all.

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

function bell(ac: AudioContext, out: AudioNode, freq: number, at: number, gain: number, decay: number) {
  for (const [mult, g, type] of [
    [1, 1, 'sine'],
    [2.01, 0.25, 'sine'],
    [3.0, 0.08, 'triangle'],
  ] as const) {
    const o = ac.createOscillator()
    const env = ac.createGain()
    o.type = type
    o.frequency.setValueAtTime(freq * mult, at)
    env.gain.setValueAtTime(0.0001, at)
    env.gain.exponentialRampToValueAtTime(gain * g, at + 0.012)
    env.gain.exponentialRampToValueAtTime(0.0001, at + decay)
    o.connect(env).connect(out)
    o.start(at)
    o.stop(at + decay + 0.05)
  }
}

export function playWakeChime(volume = 0.22) {
  const ac = context()
  if (!ac) return
  const t = ac.currentTime + 0.01

  const master = ac.createGain()
  master.gain.value = volume
  const tone = ac.createBiquadFilter()
  tone.type = 'lowpass'
  tone.frequency.value = 5200
  master.connect(tone).connect(ac.destination)

  // A short feedback echo gives the chime some air without a reverb file.
  const echo = ac.createDelay(0.5)
  echo.delayTime.value = 0.13
  const fb = ac.createGain()
  fb.gain.value = 0.28
  const wet = ac.createGain()
  wet.gain.value = 0.35
  master.connect(echo)
  echo.connect(fb).connect(echo)
  echo.connect(wet).connect(tone)

  bell(ac, master, 659.25, t, 0.9, 0.55) // E5
  bell(ac, master, 987.77, t + 0.085, 0.8, 0.7) // B5
  bell(ac, master, 1975.5, t + 0.17, 0.12, 0.45) // B6 shimmer
}
