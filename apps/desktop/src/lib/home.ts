// What the Home page and the menu work out from the app's own data. No React here, so it can be tested
// on its own; `L` is the translator (useT).
import type { Reminder, Task } from './api'

type Say = (en: string, vars?: Record<string, string | number>) => string

export function greetingFor(hour: number): 'Good morning' | 'Good afternoon' | 'Good evening' {
  if (hour >= 4 && hour < 12) return 'Good morning'
  if (hour >= 12 && hour < 17) return 'Good afternoon'
  return 'Good evening'
}

export type TaskState = 'todo' | 'doing' | 'done'
export const taskState = (t: Task): TaskState => (t.done ? 'done' : t.started_at ? 'doing' : 'todo')
export const STATE_NAME: Record<TaskState, string> = { todo: 'To do', doing: 'In progress', done: 'Done' }
/** What a click on its circle makes of a task. */
export const NEXT_STATE: Record<TaskState, TaskState> = { todo: 'doing', doing: 'done', done: 'todo' }

const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime() / 1000

/** Today's list: what is open and what was finished today, in the order it was added, so ticking a task does not move it. */
export const todayTasks = (all: Task[], now: Date) =>
  all.filter((t) => !t.done || (t.done_at ?? 0) >= startOfDay(now)).sort((a, b) => a.created_at - b.created_at)

/** Alarms, timers and reminders still to come, the nearest first. `now` is in seconds. */
export const upcoming = (all: Reminder[], now: number) =>
  all.filter((r) => !r.fired && r.due_at > now).sort((a, b) => a.due_at - b.due_at)

const WHEN: Record<'alarm' | 'reminder', [string, string, string]> = {
  alarm: ['alarm at {time}', 'alarm tomorrow at {time}', 'alarm on {date} at {time}'],
  reminder: ['reminder at {time}', 'reminder tomorrow at {time}', 'reminder on {date} at {time}'],
}
/** The nearest alarm, timer or reminder in a few words: "alarm tomorrow at 6:30 am", or "no alarms set". */
export function nextUp(all: Reminder[], now: Date, L: Say, f: { time: (ts: number) => string; date: (ts: number) => string }): string {
  const r = upcoming(all, now.getTime() / 1000)[0]
  if (!r) return L('no alarms set')
  const vars = { time: f.time(r.due_at), date: f.date(r.due_at) }
  if (r.kind === 'timer') return L('timer ends at {time}', vars)
  // by the calendar, not by adding 24 hours: a clock change makes a day longer or shorter
  const day = (n: number) => startOfDay(new Date(now.getFullYear(), now.getMonth(), now.getDate() + n))
  const words = WHEN[r.kind === 'alarm' ? 'alarm' : 'reminder']
  return L(words[r.due_at < day(1) ? 0 : r.due_at < day(2) ? 1 : 2], vars)
}

/** Home asks the weather service by itself at most this often. */
export const WEATHER_EVERY_S = 30 * 60
export const weatherDue = (checkedAt: number | null, now: number) => checkedAt == null || now - checkedAt >= WEATHER_EVERY_S || now < checkedAt
/** Older than this it is no longer shown as the weather now (the service could not be reached meanwhile). */
export const WEATHER_OLD_S = 90 * 60

/** The weather service's conditions, in words that fit after "27° and ...". */
const SKY: Record<string, string> = {
  clear: 'clear',
  partly: 'partly cloudy',
  overcast: 'overcast',
  fog: 'foggy',
  drizzle: 'drizzling',
  rain: 'raining',
  snow: 'snowing',
  storm: 'stormy',
}
export function weatherWords(w: { city: string; temperature_c: number | null; condition: string }, L: Say): string {
  const sky = SKY[w.condition]
  if (w.temperature_c == null) return ''
  const deg = `${Math.round(w.temperature_c)}°`
  return sky ? L('{deg} and {sky} in {city}', { deg, sky: L(sky), city: w.city }) : L('{deg} in {city}', { deg, city: w.city })
}

/** The features that are switched on and use the internet. `null` while that is not known yet. */
export function onlineParts(
  tools: { weather_enabled: boolean; web_search_enabled: boolean; news_enabled: boolean; youtube_api_key_set: boolean } | null,
  music: { online_enabled: boolean } | null,
  spotify: { connected: boolean } | null,
): string[] | null {
  if (!tools || !music || !spotify) return null
  const parts: [string, boolean][] = [
    ['Weather', tools.weather_enabled],
    ['Web search', tools.web_search_enabled],
    ['News', tools.news_enabled],
    ['YouTube', tools.youtube_api_key_set],
    ['Online music', music.online_enabled],
    ['Spotify', spotify.connected],
  ]
  return parts.filter(([, on]) => on).map(([name]) => name)
}

/** Where things run. `here`: this page is on the PC itself, not on a paired device. */
export const placeText = (here: boolean) =>
  here ? 'Running offline on this PC. Nothing leaves it.' : 'KOCHERLA runs on your computer. This page only connects to it.'
