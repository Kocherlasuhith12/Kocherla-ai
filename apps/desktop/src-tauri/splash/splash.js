// The loading screen's light. The orb, its ring and the wave are drawn by the same code as in the pill and the
// card (fire.js is src/lib/fire.ts without its types: `npm run splash`). It moves with Windows' animations off,
// too, as the card does while KOCHERLA thinks.
import { advance, drawOrb, drawWave, newFire } from './fire.js'

const ORB = 176 // the orb's square, in CSS px, with room for its glow
const HIGH = 220 // the height of the wave
const BIG = 1.8 // the wave is the pill's, drawn larger
const body = document.body
const ring = newFire()
const sea = newFire()
let state = 'starting' // then 'leaving', or 'failed'

function layer(id, width, height) {
  const el = document.getElementById(id)
  const g = el.getContext('2d')
  return (draw) => {
    const sharp = window.devicePixelRatio
    const [w, h] = [Math.round(width() * sharp), Math.round(height * sharp)]
    if (el.width !== w || el.height !== h) [el.width, el.height] = [w, h]
    g.setTransform(1, 0, 0, 1, 0, 0)
    g.clearRect(0, 0, w, h)
    g.setTransform(sharp, 0, 0, sharp, 0, 0)
    draw(g)
  }
}
const orb = layer('orb', () => ORB, ORB)
const wave = layer('wave', () => window.innerWidth, HIGH)

let last = 0
let wide = 0
function frame(now) {
  requestAnimationFrame(frame)
  if (now - last < 30) return // about 30 pictures a second: the computer is busy starting the assistant
  const dt = Math.min((now - last) / 1000, 0.05)
  last = now
  const failed = state === 'failed'
  const turns = advance(ring, dt, failed ? 'idle' : state === 'leaving' ? 'speaking' : 'thinking', 1, failed)
  const rolls = advance(sea, dt, failed ? 'idle' : 'listening', 0.2 + 0.07 * Math.sin(now / 900) + 0.05 * Math.sin(now / 370), failed)
  if (!turns && !rolls && window.innerWidth === wide) return
  wide = window.innerWidth
  orb((g) => drawOrb(g, ORB, 32, 56, ring))
  wave((g) => {
    g.save()
    g.scale(BIG, BIG)
    drawWave(g, window.innerWidth / BIG, HIGH / BIG, sea)
    g.restore()
    // nothing of it inside the K's round opening, where the orb is
    const x = window.innerWidth / 2 + 73
    const hole = g.createRadialGradient(x, HIGH / 2, 58, x, HIGH / 2, 90)
    hole.addColorStop(0, '#000')
    hole.addColorStop(1, 'transparent')
    g.globalCompositeOperation = 'destination-out'
    g.fillStyle = hole
    g.fillRect(x - 90, 0, 180, HIGH)
    g.globalCompositeOperation = 'source-over'
  })
}
requestAnimationFrame(frame)

// Both are called from the Rust side (main.rs). No Tauri API is exposed to this page.
/** KOCHERLA is ready: the fire opens into the page that comes next, white by day and black in the evening. The
    address ends in #open when it is done. The AI models load at the same time and can hold up the pictures for a
    moment: the motion then waits, and nothing of it is skipped. */
window.leave = (day) => {
  if (state !== 'starting') return
  body.classList.toggle('day', day)
  body.classList.add((state = 'leaving'))
  const motion = document.getAnimations().filter((a) => ['open', 'back', 'swell', 'gone'].includes(a.animationName))
  for (const a of motion) a.pause()
  let at = 0
  let before = 0
  const step = (now) => {
    if (before) at += Math.min(now - before, 34)
    before = now
    for (const a of motion) a.currentTime = at
    if (at < 700) requestAnimationFrame(step)
    else location.hash = 'open'
  }
  requestAnimationFrame(step)
}
/** The backend could not start: the fire comes to rest and the reason is shown. It is called more than once. */
window.showError = (text) => {
  if (state === 'failed') return
  body.classList.add((state = 'failed'))
  document.getElementById('msg').textContent = text
}
