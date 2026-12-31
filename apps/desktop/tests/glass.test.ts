// The glass setting, the lens map and what Home works out. Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Reminder } from '../src/lib/api.ts'
import { lensPixels, savedGlass } from '../src/lib/glass.ts'
import { greetingFor, upcoming, weatherDue, WEATHER_EVERY_S } from '../src/lib/home.ts'

test('the glass setting: the saved choice wins, otherwise the system decides', () => {
  assert.equal(savedGlass('clear', true), 'clear')
  assert.equal(savedGlass('solid', false), 'solid')
  assert.equal(savedGlass(null, false), 'frosted')
  assert.equal(savedGlass(null, true), 'solid')
  assert.equal(savedGlass('something else', false), 'frosted')
})

test('the lens is flat in the middle and looks inward at every edge', () => {
  const { data, W, H } = lensPixels(200, 80, 40, 26)
  assert.deepEqual([W, H], [100, 40])
  const at = (x: number, y: number) => [data[(y * W + x) * 4], data[(y * W + x) * 4 + 1]]
  assert.deepEqual(at(50, 20), [128, 128]) // middle: nothing moves
  assert.ok(at(0, 20)[0] > 200 && at(W - 1, 20)[0] < 56) // left looks right, right looks left
  assert.ok(at(50, 0)[1] > 200 && at(50, H - 1)[1] < 56) // top looks down, bottom looks up
  // never outward: that would pull in the transparent area outside the glass
  for (let y = 0; y < H; y++) {
    for (let x = 0; x < W; x++) {
      const [r, g] = at(x, y)
      assert.ok(x < W / 2 ? r >= 127 : r <= 128)
      assert.ok(y < H / 2 ? g >= 127 : g <= 128)
    }
  }
})

test('the greeting follows the clock', () => {
  assert.deepEqual([3, 4, 11, 12, 16, 17, 23].map(greetingFor), [
    'Good evening', 'Good morning', 'Good morning', 'Good afternoon', 'Good afternoon', 'Good evening', 'Good evening',
  ])
})

test('next up: only what is still to come, the nearest first', () => {
  const r = (id: string, due_at: number, fired = 0): Reminder => ({ id, text: id, due_at, created_at: 0, fired, kind: 'reminder' })
  assert.deepEqual(upcoming([r('late', 300), r('past', 50), r('soon', 200), r('rang', 250, 1)], 100).map((x) => x.id), ['soon', 'late'])
})

test('Home asks the weather service at most every half hour', () => {
  assert.equal(weatherDue(null, 1000), true)
  assert.equal(weatherDue(1000, 1000 + WEATHER_EVERY_S - 1), false)
  assert.equal(weatherDue(1000, 1000 + WEATHER_EVERY_S), true)
  assert.equal(weatherDue(1000, 500), true) // the computer's clock was put back
})
