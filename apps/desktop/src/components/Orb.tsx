import { useEffect, useState } from 'react'
import { VoiceRing, type VoiceOrbState } from 'voice-ring'
import type { Theme } from '../lib/daytime'
import type { VoiceState } from '../lib/voice'

// --ring is less than 1 while the player is there (index.css)
const SIZE = { full: 'w-[calc(var(--ring,1)*min(23rem,38vh,72vw,max(9.5rem,100vh-30.5rem)))]', small: 'w-[calc(var(--ring,1)*min(16rem,25vh))]', tiny: 'w-[calc(var(--ring,1)*min(10rem,15vh))]' }
const RING: Record<VoiceState, VoiceOrbState> = { off: 'idle', idle: 'idle', listening: 'listening', thinking: 'processing', speaking: 'speaking' }

/**
 * The assistant's presence on the Voice Assistant page: a ring of light that bends with your voice while
 * listening and with the assistant's own voice while speaking. It is given the loudness only and does not
 * open the microphone. Off: dim, and still once it is round again. It is smaller when there is
 * much to read below it.
 */
export function Orb({ state, level, outputLevel, theme, size = 'full' }: { state: VoiceState; level: number; outputLevel?: () => number; theme: Theme; size?: keyof typeof SIZE }) {
  const off = state === 'off'
  const [settled, setSettled] = useState(off)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(off), off ? 1200 : 0)
    return () => clearTimeout(timer)
  }, [off])
  return (
    <div className={`orb relative aspect-square ${SIZE[size]} transition-all duration-700 ${off ? 'opacity-45' : ''}`} aria-hidden>
      {/* larger than its box, because the ring keeps room for its glow; the factors bring speech (RMS) up to 0..1 */}
      <VoiceRing
        size={440}
        state={RING[state]}
        theme={theme}
        paused={off && settled}
        level={() => Math.min(1, state === 'speaking' ? (outputLevel?.() ?? 0) * 5 : level * 6)}
        className="pointer-events-none absolute -left-1/4 -top-1/4 max-w-none"
        style={{ width: '150%', height: '150%' }}
      />
    </div>
  )
}
