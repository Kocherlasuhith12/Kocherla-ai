// The day toggle: what the clock says, and what was chosen by hand. Run with: npm test
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import { choiceFor, moved, nextChange, partAt, partNow, savedChoice, settingOf, themeOf, type Choice, type DayPart } from '../src/lib/daytime.ts'

const at = (h: number, m = 0, d = 31) => new Date(2026, 11, d, h, m)

test('the toggle follows the clock', () => {
  const says: [number, number, DayPart][] = [[0, 0, 'night'], [5, 59, 'night'], [6, 0, 'morning'], [12, 0, 'morning'], [16, 59, 'morning'], [17, 0, 'evening'], [19, 59, 'evening'], [20, 0, 'night'], [23, 59, 'night']]
  for (const [h, m, part] of says) assert.equal(partAt(at(h, m)), part, `${h}:${m}`)
  assert.deepEqual([nextChange(at(3)), nextChange(at(6)), nextChange(at(17)), nextChange(at(20))], [at(6), at(17), at(20), new Date(2027, 0, 1, 6)])
  assert.deepEqual((['morning', 'evening', 'night'] as const).map(themeOf), ['light', 'dark', 'dark'])
})

test('moved by hand it stays until the next change, then the clock decides again', () => {
  const c = moved('morning', at(18))
  assert.deepEqual([at(18), at(19, 59), at(20), at(23)].map((t) => partNow(c, t)), ['morning', 'morning', 'night', 'night'])
  assert.equal(settingOf(c), 'auto')
  assert.equal(moved('evening', at(18)), null)
})

test('always white or black, and back to the clock', () => {
  for (const s of ['light', 'dark', 'auto'] as const) assert.equal(settingOf(choiceFor(s)), s)
  assert.equal(partNow(choiceFor('light'), at(23)), 'morning')
  assert.equal(partNow(choiceFor('dark'), at(9)), 'night')
  assert.equal(partNow(moved('evening', at(9)), at(18)), 'evening') // the toggle ends "always"
})

test('what was saved is checked', () => {
  const c = moved('night', at(9))
  assert.deepEqual(savedChoice(JSON.stringify(c)), c)
  for (const bad of [null, '', 'null', '{', '3', '{"part":"noon","until":null}', '{"part":"night"}']) assert.equal(savedChoice(bad), null, String(bad))
})

test('the first paint in index.html has the same colour', () => {
  const script = readFileSync(new URL('../index.html', import.meta.url), 'utf8').match(/<script>([\s\S]*?)<\/script>/)![1]
  const paint = (now: Date, saved: string | null) => {
    let dark = true
    class Clock extends Date {
      constructor() { super(now.getTime()) }
      static now() { return now.getTime() }
    }
    const document = { documentElement: { classList: { remove: () => { dark = false } }, dataset: {} } }
    new Function('localStorage', 'document', 'location', 'Date', script)({ getItem: () => saved }, document, { hash: '' }, Clock)
    return dark ? 'dark' : 'light'
  }
  const choices: Choice[] = [null, choiceFor('light'), choiceFor('dark'), moved('morning', at(18)), moved('night', at(9))]
  for (const c of choices)
    for (let h = 0; h < 24; h++) assert.equal(paint(at(h), JSON.stringify(c)), themeOf(partNow(c, at(h))), `${h}:00 ${JSON.stringify(c)}`)
  assert.equal(paint(at(9), '{'), 'light')
})
