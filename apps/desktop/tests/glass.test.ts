// The look setting and the lens of the glass look. Run with: npm test
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { lensPixels, savedLook } from '../src/lib/glass.ts'

test('the look: the saved choice wins, otherwise plain black and white', () => {
  assert.equal(savedLook('clear'), 'clear')
  assert.equal(savedLook('frosted'), 'frosted')
  assert.equal(savedLook('solid'), 'solid')
  assert.equal(savedLook(null), 'solid')
  assert.equal(savedLook('something else'), 'solid')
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
