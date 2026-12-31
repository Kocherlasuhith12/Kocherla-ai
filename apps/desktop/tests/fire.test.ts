// The overlay's orb, ring and wave: when they move and when they rest. Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { advance, newFire, type Fire, type Mood } from '../src/lib/fire.ts'

const run = (f: Fire, seconds: number, mood: Mood, level: number, calm: boolean) => {
  let moved = false
  for (let s = 0; s < seconds; s += 1 / 60) moved = advance(f, 1 / 60, mood, level, calm)
  return moved
}

test('with Windows’ animations off it rests while waiting, and moves while KOCHERLA is at work', () => {
  const f = newFire()
  assert.equal(advance(f, 1 / 60, 'idle', 0, true), false) // nothing to draw from the start
  for (const mood of ['listening', 'thinking', 'speaking'] as const) {
    const t = f.t
    assert.equal(run(f, 1, mood, 0.5, true), true, mood)
    assert.ok(f.t > t + 0.5, mood)
    assert.equal(run(f, 4, 'idle', 0.5, true), false, `after ${mood}`)
    assert.deepEqual([f.level, f.open, f.think, f.swell, f.pace], [0, 0, 0, 0, 0], `after ${mood}`)
  }
})

test('with animations on it drifts while waiting', () => {
  const f = newFire()
  assert.equal(run(f, 2, 'idle', 0, false), true)
  assert.ok(f.t > 1)
})

test('it follows the voice, and only a voice', () => {
  const f = newFire()
  run(f, 2, 'listening', 0.4, false)
  assert.ok(Math.abs(f.level - 0.4) < 0.01)
  assert.deepEqual([f.open, f.swell, f.think], [1, 0, 0]) // yours: the orb itself does not grow
  run(f, 2, 'speaking', 7, false)
  assert.deepEqual([f.level, f.open, f.swell], [1, 1, 1]) // never above 1
  run(f, 2, 'thinking', 0.9, false)
  assert.deepEqual([f.level, f.open, f.swell, f.think], [0, 0, 0, 1])
})
