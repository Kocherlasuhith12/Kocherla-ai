// What the Home page works out from the app's own data. No React here, so it can be tested on its own.
import type { Reminder } from './api'

export function greetingFor(hour: number): 'Good morning' | 'Good afternoon' | 'Good evening' {
  if (hour >= 4 && hour < 12) return 'Good morning'
  if (hour >= 12 && hour < 17) return 'Good afternoon'
  return 'Good evening'
}

/** Alarms, timers and reminders still to come, the nearest first. `now` is in seconds. */
export const upcoming = (all: Reminder[], now: number) =>
  all.filter((r) => !r.fired && r.due_at > now).sort((a, b) => a.due_at - b.due_at)

/** Home asks the weather service by itself at most this often. */
export const WEATHER_EVERY_S = 30 * 60
export const weatherDue = (checkedAt: number | null, now: number) => checkedAt == null || now - checkedAt >= WEATHER_EVERY_S || now < checkedAt
