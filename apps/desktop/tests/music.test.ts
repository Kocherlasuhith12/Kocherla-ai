// Music page helpers. Run with: npm test   (Node's built-in test runner; no extra packages)
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { clock, downloadPercent, moveItem, musicSocketUrl, nextRepeat, shownPosition, sourceBadge } from '../src/lib/music.ts'

test('clock formats seconds, hours and unknown lengths', () => {
  assert.equal(clock(0), '0:00')
  assert.equal(clock(187.9), '3:07')
  assert.equal(clock(3723), '1:02:03')
  assert.equal(clock(null), '–:––')
  assert.equal(clock(Number.NaN), '–:––')
  assert.equal(clock(-1), '–:––')
})

test('repeat cycles off, all, one', () => {
  assert.equal(nextRepeat('off'), 'all')
  assert.equal(nextRepeat('all'), 'one')
  assert.equal(nextRepeat('one'), 'off')
})

test('source badge says honestly whether a song needs the internet', () => {
  assert.equal(sourceBadge('local', true).label, 'On this device')
  assert.equal(sourceBadge('download', true).label, 'Downloaded · offline')
  assert.equal(sourceBadge('internet_archive', false).label, 'Internet Archive · online')
  assert.equal(sourceBadge('youtube', false).tone, 'indigo')
  assert.equal(sourceBadge('something-new', false).label, 'Online')
})

test('moveItem reorders a copy and ignores bad positions', () => {
  const q = ['a', 'b', 'c', 'd']
  assert.deepEqual(moveItem(q, 3, 1), ['a', 'd', 'b', 'c'])
  assert.deepEqual(moveItem(q, 0, 3), ['b', 'c', 'd', 'a'])
  assert.deepEqual(moveItem(q, 5, 0), q)
  assert.deepEqual(q, ['a', 'b', 'c', 'd']) // the original is untouched
})

test('download progress', () => {
  assert.equal(downloadPercent({ bytes: 50, total: 200, state: 'downloading' }), 25)
  assert.equal(downloadPercent({ bytes: 50, total: null, state: 'downloading' }), null)
  assert.equal(downloadPercent({ bytes: 0, total: null, state: 'done' }), 100)
  assert.equal(downloadPercent({ bytes: 300, total: 200, state: 'downloading' }), 100)
})

test('seek slider shows the dragged position, kept inside the song', () => {
  assert.equal(shownPosition(10, null, 100), 10)
  assert.equal(shownPosition(10, 40, 100), 40)
  assert.equal(shownPosition(10, 140, 100), 100)
  assert.equal(shownPosition(-3, null, null), 0)
})

test('music socket follows the page origin (Vite proxy in development)', () => {
  assert.equal(musicSocketUrl({ protocol: 'http:', host: '127.0.0.1:5173' }), 'ws://127.0.0.1:5173/ws/music')
  assert.equal(musicSocketUrl({ protocol: 'https:', host: 'x' }), 'wss://x/ws/music')
})
