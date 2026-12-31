// The look setting (plain, or Liquid Glass), and the lens that bends what is behind a glass surface
// near its edge. The lens is an SVG displacement filter used as a backdrop filter; only Chromium (the
// KOCHERLA window, Chrome, Edge) draws those, other browsers get plain blurred glass (index.css).

export type GlassLevel = 'solid' | 'frosted' | 'clear'
export const GLASS_LEVELS: readonly GlassLevel[] = ['solid', 'frosted', 'clear']

/** Where the choice is kept. Not `glass`, which was saved when glass was the standard look. */
export const LOOK_KEY = 'look'

/** The saved choice; without one: solid, the plain black and white look. */
export const savedLook = (saved: string | null): GlassLevel => GLASS_LEVELS.find((g) => g === saved) ?? 'solid'

/**
 * The lens as displacement pixels (RGBA): red and green say how far inward each point looks for its
 * colour (128 = not at all). Flat in the middle; within `bezel` px of the edge it follows the curve
 * of a round glass rim, strongest at the very edge. Half resolution: the browser smooths it.
 */
export function lensPixels(w: number, h: number, radius: number, bezel: number, step = 2) {
  const W = Math.ceil(w / step)
  const H = Math.ceil(h / step)
  const data = new Uint8ClampedArray(W * H * 4)
  for (let j = 0, k = 0; j < H; j++) {
    for (let i = 0; i < W; i++, k += 4) {
      const x = (i + 0.5) * step - w / 2
      const y = (j + 0.5) * step - h / 2
      const qx = Math.abs(x) - (w / 2 - radius)
      const qy = Math.abs(y) - (h / 2 - radius)
      let nx = 0
      let ny = 0
      let depth: number // distance to the edge
      if (qx > 0 && qy > 0) {
        const l = Math.hypot(qx, qy)
        depth = radius - l
        nx = qx / l
        ny = qy / l
      } else if (qx > qy) {
        depth = radius - qx
        nx = 1
      } else {
        depth = radius - qy
        ny = 1
      }
      let m = 0
      if (depth < bezel) {
        const t = 1 - Math.max(0, depth) / bezel
        m = 1 - Math.sqrt(1 - t * t)
      }
      data[k] = 128 - 127 * m * nx * Math.sign(x)
      data[k + 1] = 128 - 127 * m * ny * Math.sign(y)
      data[k + 2] = 128
      data[k + 3] = 255
    }
  }
  return { data, W, H }
}

const NS = 'http://www.w3.org/2000/svg'
const maps = new Map<string, string>() // same size, same picture
let filters: SVGDefsElement | null = null
let count = 0

function lensImage(w: number, h: number, r: number, bezel: number): string {
  const key = `${w}x${h}x${r}`
  let url = maps.get(key)
  if (!url) {
    const { data, W, H } = lensPixels(w, h, r, bezel)
    const c = document.createElement('canvas')
    c.width = W
    c.height = H
    c.getContext('2d')!.putImageData(new ImageData(data, W, H), 0, 0)
    url = c.toDataURL()
    if (maps.size > 40) maps.clear() // resizing a window makes many sizes
    maps.set(key, url)
  }
  return url
}

const attrs = (n: Element, o: Record<string, string | number>) => Object.entries(o).forEach(([k, v]) => n.setAttribute(k, String(v)))

export const canLens = () => /Chrome\//.test(navigator.userAgent)

/** Give one glass element its lens, and keep it fitted to the element's size. Returns the clean-up. */
export function attachLens(el: HTMLElement): () => void {
  if (!canLens()) return () => {}
  if (!filters) {
    const svg = document.createElementNS(NS, 'svg')
    attrs(svg, { width: 0, height: 0, 'aria-hidden': 'true', style: 'position:absolute' })
    filters = document.createElementNS(NS, 'defs')
    svg.append(filters)
    document.body.append(svg)
  }
  const id = `lens-${++count}`
  const f = document.createElementNS(NS, 'filter')
  attrs(f, { id, filterUnits: 'userSpaceOnUse', primitiveUnits: 'userSpaceOnUse', 'color-interpolation-filters': 'sRGB', x: 0, y: 0 })
  const image = document.createElementNS(NS, 'feImage')
  attrs(image, { result: 'map', preserveAspectRatio: 'none', x: 0, y: 0 })
  const bend = document.createElementNS(NS, 'feDisplacementMap')
  attrs(bend, { in: 'SourceGraphic', in2: 'map', xChannelSelector: 'R', yChannelSelector: 'G' })
  f.append(image, bend)
  filters.append(f)

  let last = ''
  let timer: ReturnType<typeof setTimeout> | undefined
  const fit = () => {
    const w = el.offsetWidth
    const h = el.offsetHeight
    if (!w || !h || last === `${w}x${h}`) return
    last = `${w}x${h}`
    const r = Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, w / 2, h / 2)
    attrs(f, { width: w, height: h })
    attrs(image, { width: w, height: h, href: lensImage(w, h, r, Math.min(r, 26)) })
    attrs(bend, { scale: Math.min(64, h * 0.9) })
    el.style.setProperty('--lens', `url(#${id})`)
    el.dataset.lens = ''
  }
  const watch = new ResizeObserver(() => {
    clearTimeout(timer)
    timer = setTimeout(fit, last ? 90 : 0) // while a window is being resized, wait for it to settle
  })
  watch.observe(el)
  return () => {
    watch.disconnect()
    clearTimeout(timer)
    f.remove()
  }
}
