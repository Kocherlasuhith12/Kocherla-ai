// What Home and the menu work out from the app's own data. Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import type { Reminder, Task } from '../src/lib/api.ts'
import { greetingFor, NEXT_STATE, nextUp, onlineParts, placeText, STATE_NAME, taskState, todayTasks, upcoming, weatherDue, WEATHER_EVERY_S, weatherWords } from '../src/lib/home.ts'
import { entryName, entryOf, findPages, GROUPS, PAGES, startPage, TABS, type Page } from '../src/lib/nav.ts'

/** The translator in English: only fills in the values. */
const L = (en: string, vars: Record<string, string | number> = {}) => en.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k]))
const secs = (...d: [number, number, number, number?, number?]) => new Date(...(d as [number, number, number])).getTime() / 1000

test('the greeting follows the clock', () => {
  assert.deepEqual([3, 4, 11, 12, 16, 17, 23].map(greetingFor), [
    'Good evening', 'Good morning', 'Good morning', 'Good afternoon', 'Good afternoon', 'Good evening', 'Good evening',
  ])
})

test('today: what is open and what was finished today, and a ticked task keeps its place', () => {
  const now = new Date(2026, 5, 10, 9, 0)
  const t = (id: string, created_at: number, done_at: number | null = null): Task => ({ id, text: id, created_at, done: done_at ? 1 : 0, done_at, started_at: null })
  const list = [
    t('new', secs(2026, 5, 10, 8)),
    t('old and open', secs(2026, 5, 1)),
    t('done today', secs(2026, 5, 9), secs(2026, 5, 10, 0, 1)),
    t('done yesterday', secs(2026, 5, 8), secs(2026, 5, 9, 23, 59)),
  ]
  assert.deepEqual(todayTasks(list, now).map((x) => x.id), ['old and open', 'done today', 'new'])
  assert.deepEqual(todayTasks([], now), [])
})

test('a task goes from to do over in progress to done, and round again', () => {
  const t: Task = { id: 'a', text: 'a', created_at: 0, done: 0, done_at: null, started_at: null }
  assert.equal(taskState(t), 'todo')
  assert.equal(taskState({ ...t, started_at: 5 }), 'doing')
  assert.equal(taskState({ ...t, started_at: 5, done: 1, done_at: 9 }), 'done')
  assert.deepEqual((['todo', 'doing', 'done'] as const).map((s) => STATE_NAME[NEXT_STATE[s]]), ['In progress', 'Done', 'To do'])
})

const r = (id: string, due_at: number, kind: Reminder['kind'] = 'reminder', fired = 0): Reminder => ({ id, text: id, due_at, created_at: 0, fired, kind })

test('next up: only what is still to come, the nearest first', () => {
  assert.deepEqual(upcoming([r('late', 300), r('past', 50), r('soon', 200), r('rang', 250, 'reminder', 1)], 100).map((x) => x.id), ['soon', 'late'])
})

test('next up in words: today, tomorrow or a date, by the calendar', () => {
  const now = new Date(2026, 5, 10, 22, 0)
  const f = { time: (ts: number) => new Date(ts * 1000).toTimeString().slice(0, 5), date: (ts: number) => `day ${new Date(ts * 1000).getDate()}` }
  const say = (due: number, kind: Reminder['kind']) => nextUp([r('x', due, kind)], now, L, f)
  assert.equal(nextUp([], now, L, f), 'no alarms set')
  assert.equal(say(secs(2026, 5, 10, 21), 'alarm'), 'no alarms set') // already over
  assert.equal(say(secs(2026, 5, 10, 23, 30), 'alarm'), 'alarm at 23:30')
  assert.equal(say(secs(2026, 5, 11, 6, 30), 'alarm'), 'alarm tomorrow at 06:30') // 8.5 hours away, but tomorrow
  assert.equal(say(secs(2026, 5, 11, 23, 30), 'reminder'), 'reminder tomorrow at 23:30') // more than 24 hours away, still tomorrow
  assert.equal(say(secs(2026, 5, 12, 6, 30), null), 'reminder on day 12 at 06:30') // saved before kinds existed
  assert.equal(say(secs(2026, 5, 10, 22, 5), 'timer'), 'timer ends at 22:05')
})

test('Home asks the weather service at most every half hour', () => {
  assert.equal(weatherDue(null, 1000), true)
  assert.equal(weatherDue(1000, 1000 + WEATHER_EVERY_S - 1), false)
  assert.equal(weatherDue(1000, 1000 + WEATHER_EVERY_S), true)
  assert.equal(weatherDue(1000, 500), true) // the computer's clock was put back
})

test('the weather in words; an unknown condition is left out, not guessed', () => {
  assert.equal(weatherWords({ city: 'Pune', temperature_c: 27.4, condition: 'clear' }, L), '27° and clear in Pune')
  assert.equal(weatherWords({ city: 'Pune', temperature_c: -0.4, condition: 'partly' }, L), '0° and partly cloudy in Pune')
  assert.equal(weatherWords({ city: 'Pune', temperature_c: 27, condition: 'unknown' }, L), '27° in Pune')
  assert.equal(weatherWords({ city: 'Pune', temperature_c: null, condition: 'clear' }, L), '')
})

test('the tooltip on "nothing leaves it" names every feature that is switched on and goes online', () => {
  const off = { weather_enabled: false, web_search_enabled: false, news_enabled: false, youtube_api_key_set: false }
  const quiet = { online_enabled: false }
  const none = { connected: false }
  assert.deepEqual(onlineParts(off, quiet, none), [])
  for (const k of Object.keys(off)) assert.equal(onlineParts({ ...off, [k]: true }, quiet, none)?.length, 1, k)
  assert.deepEqual(onlineParts({ ...off, weather_enabled: true }, { online_enabled: true }, { connected: true }), ['Weather', 'Online music', 'Spotify'])
  assert.equal(onlineParts(null, quiet, none), null) // not known yet
  assert.match(placeText(true), /this PC/)
  assert.doesNotMatch(placeText(false), /this PC/) // opened on a phone or an iPad
})

test('the menu has 14 entries, and every page is one of them or a tab in one', () => {
  const entries = GROUPS.flatMap((g) => g.pages)
  assert.deepEqual(GROUPS.map((g) => g.pages.length), [7, 3, 4])
  const reached = entries.flatMap((e) => TABS[e]?.tabs.map((t) => t.id) ?? [e])
  assert.deepEqual([...reached].sort(), PAGES.map((p) => p.id).sort())
  assert.deepEqual((['engines', 'tools', 'system', 'models', 'home'] as Page[]).map(entryOf), ['models', 'security', 'settings', 'models', 'home'])
  assert.deepEqual((['models', 'security', 'settings', 'notes'] as Page[]).map(entryName), ['AI Models & Engines', 'Security & Permissions', 'Settings', 'Notes'])
})

test('the address opens its page; anything else opens the Voice Assistant', () => {
  assert.equal(startPage('#home'), 'home')
  assert.equal(startPage(''), 'assistant')
  assert.equal(startPage('#no-such-page'), 'assistant')
})

test('the menu search: names first, then other words, in English and the interface language', () => {
  const same = (label: string) => label
  assert.deepEqual(findPages('  ', same), [])
  assert.equal(findPages('mus', same)[0], 'music')
  assert.equal(findPages('ALARM', same)[0], 'reminders')
  assert.equal(findPages('timer', same)[0], 'reminders')
  assert.equal(findPages('companion', same)[0], 'mobile')
  assert.equal(findPages('inference', same)[0], 'engines') // a tab is found by its own name
  assert.deepEqual(findPages('AI Models & Engines', same), ['models']) // and the entry by its name in the menu
  assert.deepEqual(findPages('permissions', same), ['tools', 'security'])
  assert.deepEqual(findPages('zzzz', same), [])
  const telugu = (label: string) => (label === 'Music' ? 'సంగీతం' : label)
  assert.equal(findPages('సంగీ', telugu)[0], 'music')
  assert.equal(findPages('music', telugu)[0], 'music')
})
