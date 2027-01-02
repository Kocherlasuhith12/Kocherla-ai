// The system check: what the service reports (backend/checkup), and its texts.

export interface CheckItem {
  id: string
  state: 'ok' | 'bad' | 'info'
  value: string
  n?: number
}
interface UnusedApp {
  name: string
  why: 'idle' | 'background'
  minutes: number
  mb: number
}
export interface AppRow extends UnusedApp {
  now?: 'closed' | 'asking' | 'background' | 'in_use' | 'not_ended' // after it was asked to close
}
export interface Report {
  order: string[]
  checks: CheckItem[]
  apps: AppRow[]
  done: boolean
  at?: number
  was?: number // the memory before apps were closed
}
/** The result of the action system_check, and of GET /api/system-check. */
export interface CheckResult {
  checks: CheckItem[]
  apps: UnusedApp[]
  at: number
}
/** The result of the actions apps_close and apps_end. */
export interface CloseResult {
  closed: { name: string; mb: number }[]
  open: { name: string; mb: number; why: NonNullable<AppRow['now']> }[]
  memory_before: number
  memory: number
}

export const ORDER = ['memory', 'processor', 'disk', 'battery', 'internet', 'security', 'microphone', 'ai', 'phone']
export const CLOSERS = ['apps_close', 'apps_end']

export const started = (order: string[]): Report => ({ order, checks: [], apps: [], done: false })
export const finished = (r: CheckResult): Report => ({ order: ORDER, checks: r.checks, apps: r.apps, done: true, at: r.at })

/** The report after apps were asked to close. */
export function after(r: Report, out: CloseResult): Report {
  const now = new Map<string, AppRow['now']>([...out.closed.map((a) => [a.name, 'closed'] as const), ...out.open.map((a) => [a.name, a.why] as const)])
  const was = r.was ?? out.memory_before
  return {
    ...r,
    apps: r.apps.map((a) => (now.has(a.name) ? { ...a, now: now.get(a.name) } : a)),
    checks: r.checks.map((c) => (c.id === 'memory' ? { ...c, n: out.memory, state: out.memory >= 85 ? 'bad' : 'ok' } : c)),
    was: out.memory < was ? was : undefined,
  }
}

/** Those that can still be asked to close. */
export const appsLeft = (r: Report) => r.apps.filter((a) => !a.now || a.now === 'in_use')

type T = (en: string, vars?: Record<string, string | number>) => string

export const sizeText = (mb: number) => (mb >= 1000 ? `${(mb / 1024).toFixed(1)} GB` : `${mb} MB`)

export function howLong(a: UnusedApp, L: T): string {
  if (a.why === 'background') return L('Only in the background')
  const h = Math.floor(a.minutes / 60)
  return h > 1 ? L('Not used for {n} hours', { n: h }) : h === 1 ? L('Not used for 1 hour') : L('Not used for {n} minutes', { n: a.minutes })
}

// “Connected” alone is a heading in strings.ts, with another Telugu and Hindi form
const status = (now: string) => (now === 'Connected now' ? 'Connected' : now)

export function checkText(c: CheckItem, L: T): string {
  const n = c.n ?? 0
  switch (`${c.id}.${c.value}`) {
    case 'memory.full':
      return L('{n}% full', { n })
    case 'processor.busy':
      return L('{n}% busy', { n })
    case 'disk.free':
      return L('{n} GB free', { n })
    case 'battery.charging':
      return L('{n}%, charging', { n })
    case 'battery.plugged':
      return L('{n}%, plugged in', { n })
    case 'battery.left':
      return `${n}%`
    case 'internet.yes':
    case 'phone.connected':
      return status(L('Connected now'))
    case 'internet.none':
    case 'phone.away':
      return L('Not connected')
    case 'internet.local':
      return L('No internet')
    case 'internet.sign_in':
      return L('Sign in needed')
    case 'security.on':
      return L('On')
    case 'security.virus_off':
      return L('Protection off')
    case 'security.firewall_off':
      return L('Firewall off')
    case 'security.virus_look':
    case 'security.firewall_look':
      return L('Needs a look')
    case 'microphone.ready':
    case 'ai.ready':
      return L('Ready')
    case 'microphone.none':
      return L('Not found')
    case 'microphone.blocked':
      return L('Blocked')
    case 'microphone.muted':
      return L('Muted')
    case 'ai.asleep':
      return L('Ready, asleep')
    case 'ai.starting':
      return L('Starting…')
    case 'ai.off':
      return L('Not running')
    default:
      return L('Not known')
  }
}

function badText(c: CheckItem, L: T): string {
  switch (c.id) {
    case 'memory':
      return L('Memory is nearly full.')
    case 'processor':
      return L('The processor is very busy.')
    case 'disk':
      return L('The disk is nearly full.')
    case 'battery':
      return L('The battery is low.')
    case 'internet':
      return c.value === 'sign_in' ? L('This Wi-Fi wants you to sign in first.') : L('There is no internet.')
    case 'security':
      return c.value === 'virus_off' ? L('Virus protection is off.') : c.value === 'firewall_off' ? L('The firewall is off.') : L('Windows Security needs a look.')
    case 'microphone':
      return c.value === 'muted' ? L('The microphone is muted.') : c.value === 'blocked' ? L('Windows’ settings block the microphone.') : L('No microphone was found.')
    default:
      return L('The AI model is not running.')
  }
}

/** "Memory is nearly full. Everything else is fine." */
export function verdict(r: Report, L: T): string {
  const bad = r.checks.filter((c) => c.state === 'bad').map((c) => badText(c, L))
  if (r.checks.some((c) => c.value === 'unknown')) bad.push(L('Some of it could not be checked.'))
  return [...bad, bad.length ? L('Everything else is fine.') : L('Everything is fine.')].join(' ')
}
