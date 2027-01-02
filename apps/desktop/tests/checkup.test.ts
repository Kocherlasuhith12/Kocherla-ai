// The system check's texts and what it shows after apps were closed. Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { after, appsLeft, checkText, finished, howLong, ORDER, sizeText, started, verdict, type CheckItem } from '../src/lib/checkup.ts'

/** The translator in English: only fills in the values. */
const L = (en: string, vars: Record<string, string | number> = {}) => en.replace(/\{(\w+)\}/g, (_, k: string) => String(vars[k]))
const c = (id: string, state: CheckItem['state'], value: string, n?: number): CheckItem => ({ id, state, value, n })
const app = (name: string, mb: number, minutes = 180) => ({ name, mb, minutes, why: 'idle' as const })

test('each check has its words', () => {
  const some = [c('memory', 'bad', 'full', 91), c('battery', 'ok', 'charging', 78), c('battery', 'bad', 'left', 12), c('internet', 'ok', 'yes'), c('phone', 'info', 'away'), c('disk', 'info', 'unknown')]
  assert.deepEqual(some.map((x) => checkText(x, L)), ['91% full', '78%, charging', '12%', 'Connected', 'Not connected', 'Not known'])
})

test('the sentence on top tells the problems first and claims nothing that was not checked', () => {
  const r = (...checks: CheckItem[]) => verdict(finished({ checks, apps: [], at: 0 }), L)
  assert.equal(r(c('memory', 'ok', 'full', 40)), 'Everything is fine.')
  assert.equal(r(c('memory', 'bad', 'full', 91), c('phone', 'info', 'away')), 'Memory is nearly full. Everything else is fine.')
  assert.equal(r(c('disk', 'info', 'unknown')), 'Some of it could not be checked. Everything else is fine.')
})

test('how long and how large', () => {
  assert.deepEqual([45, 60, 119, 180].map((m) => howLong(app('Zoom', 1, m), L)), ['Not used for 45 minutes', 'Not used for 1 hour', 'Not used for 1 hour', 'Not used for 3 hours'])
  assert.equal(howLong({ ...app('Steam', 1), why: 'background' }, L), 'Only in the background')
  assert.deepEqual([120, 999, 1600].map(sizeText), ['120 MB', '999 MB', '1.6 GB'])
})

test('closing some, then ending the last one', () => {
  const first = finished({ checks: [c('memory', 'bad', 'full', 91)], apps: [app('Zoom', 390), app('Steam', 480), app('Paint', 120)], at: 0 })
  const closed = after(first, { closed: [{ name: 'Zoom', mb: 390 }], open: [{ name: 'Paint', mb: 120, why: 'asking' }], memory_before: 91, memory: 86 })
  assert.deepEqual(closed.apps.map((a) => a.now), ['closed', undefined, 'asking'])
  assert.deepEqual([closed.checks[0].n, closed.checks[0].state, closed.was], [86, 'bad', 91])
  assert.deepEqual(appsLeft(closed).map((a) => a.name), ['Steam'])
  const ended = after(closed, { closed: [{ name: 'Paint', mb: 120 }], open: [], memory_before: 86, memory: 82 })
  assert.deepEqual([ended.checks[0].n, ended.checks[0].state, ended.was], [82, 'ok', 91]) // still against the beginning
  assert.equal(after(first, { closed: [], open: [], memory_before: 91, memory: 92 }).was, undefined)
  assert.equal(started(ORDER).done, false)
})
