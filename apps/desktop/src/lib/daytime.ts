// Morning, evening or night: what the day toggle shows, and with it the white or the black theme.
// No React here, so it can be tested on its own. index.html works out the same for the first paint.

export type DayPart = 'night' | 'evening' | 'morning'
export type Theme = 'dark' | 'light'

/** From this hour on. Morning lasts through the afternoon. */
export const STARTS: Record<DayPart, number> = { morning: 6, evening: 17, night: 20 }

export function partAt(now: Date): DayPart {
  const h = now.getHours()
  if (h >= STARTS.night || h < STARTS.morning) return 'night'
  return h >= STARTS.evening ? 'evening' : 'morning'
}

/** When the next part of the day begins. */
export function nextChange(now: Date): Date {
  const at = (day: number, hour: number) => new Date(now.getFullYear(), now.getMonth(), now.getDate() + day, hour)
  return [at(0, STARTS.morning), at(0, STARTS.evening), at(0, STARTS.night)].find((t) => t > now) ?? at(1, STARTS.morning)
}

export const themeOf = (part: DayPart): Theme => (part === 'morning' ? 'light' : 'dark')

/** Chosen by hand. `until` (ms): then the clock decides again; null: it stays. No choice: the clock decides. */
export type Choice = { part: DayPart; until: number | null } | null
export const CHOICE_KEY = 'daytime'

export const inForce = (c: Choice, now: Date): Choice => (c && (c.until === null || now.getTime() < c.until) ? c : null)
export const partNow = (c: Choice, now: Date): DayPart => inForce(c, now)?.part ?? partAt(now)

/** The toggle was moved by hand. Moved to what the clock says, it simply follows the clock again. */
export const moved = (part: DayPart, now: Date): Choice => (part === partAt(now) ? null : { part, until: nextChange(now).getTime() })

/** The setting: by the clock (also while the toggle was moved for now), or always white or black. */
export type ThemeSetting = 'auto' | Theme
export const settingOf = (c: Choice): ThemeSetting => (c && c.until === null ? themeOf(c.part) : 'auto')
export const choiceFor = (s: ThemeSetting): Choice => (s === 'auto' ? null : { part: s === 'light' ? 'morning' : 'night', until: null })

export function savedChoice(saved: string | null): Choice {
  try {
    const c = JSON.parse(saved ?? 'null') as Choice
    return c && Object.hasOwn(STARTS, c.part) && (c.until === null || typeof c.until === 'number') ? { part: c.part, until: c.until } : null
  } catch {
    return null
  }
}
