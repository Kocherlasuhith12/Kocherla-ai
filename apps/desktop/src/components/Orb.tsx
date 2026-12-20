import type { VoiceState } from '../lib/voice'

// The assistant's presence: a layered orb whose motion encodes the state.
// idle: slow breathing · listening: rings driven by mic level
// thinking: rotating conic gradient · speaking: pulsing core
export function Orb({ state, level }: { state: VoiceState; level: number }) {
  const lvl = Math.min(1, level * 6)
  const scale = state === 'listening' ? 1 + lvl * 0.18 : 1
  const off = state === 'off'
  return (
    <div className="relative grid size-64 place-items-center sm:size-72" aria-hidden>
      {state === 'listening' &&
        [0, 1, 2].map((i) => (
          <span
            key={i}
            className="absolute inset-6 rounded-full border border-teal/50"
            style={{ animation: `ring-out 2.4s ${i * 0.8}s ease-out infinite` }}
          />
        ))}
      <div
        className="absolute inset-4 rounded-full opacity-70 blur-2xl transition-all duration-700"
        style={{
          background: off
            ? 'radial-gradient(circle, #343b4f 0%, transparent 70%)'
            : state === 'speaking'
              ? 'radial-gradient(circle, #ff4d6d 0%, #ff8a3d55 45%, transparent 70%)'
              : state === 'thinking'
                ? 'radial-gradient(circle, #7c83ff 0%, #2dd4bf33 50%, transparent 70%)'
                : 'radial-gradient(circle, #2dd4bf 0%, #ff8a3d33 50%, transparent 72%)',
        }}
      />
      <div
        className="relative size-40 rounded-full p-[3px] transition-transform duration-150 sm:size-44"
        style={{
          transform: `scale(${scale})`,
          background: off
            ? 'conic-gradient(from 0deg, #232837, #343b4f, #232837)'
            : 'conic-gradient(from 0deg, #ff8a3d, #ff4d6d, #7c83ff, #2dd4bf, #ff8a3d)',
          animation:
            state === 'thinking'
              ? 'orb-spin 1.6s linear infinite'
              : state === 'idle'
                ? 'orb-breathe 5s ease-in-out infinite'
                : state === 'speaking'
                  ? 'orb-breathe 0.9s ease-in-out infinite'
                  : undefined,
        }}
      >
        <div className="grid size-full place-items-center rounded-full bg-ink-950">
          <div
            className="size-24 rounded-full transition-all duration-500"
            style={{
              background: off
                ? '#11141c'
                : 'radial-gradient(circle at 35% 30%, #ffffff22, transparent 40%), radial-gradient(circle, #ff8a3d22, #0c0e14 70%)',
              boxShadow: off ? 'none' : `0 0 ${20 + lvl * 60}px ${state === 'speaking' ? '#ff4d6d55' : '#2dd4bf44'}`,
            }}
          />
        </div>
      </div>
    </div>
  )
}
