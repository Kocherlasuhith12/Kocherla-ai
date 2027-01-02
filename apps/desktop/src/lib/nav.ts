// The menu: every page of the app, and how the search field above it finds them.
// No React here, so it can be tested on its own.

/** `also`: other words for the page, for the search field only. */
export const PAGES = [
  { id: 'home', label: 'Home', also: 'today overview start weather', icon: 'M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z' },
  { id: 'assistant', label: 'Voice Assistant', also: 'talk speak microphone hey kocherla', icon: 'M9 6a3 3 0 0 1 6 0v5a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3' },
  { id: 'conversations', label: 'Conversations', also: 'history chats transcript', icon: 'M4 4h16v12H8l-4 4z' },
  { id: 'tasks', label: 'Tasks', also: 'to-do todo list', icon: 'M8 6h13M8 12h13M8 18h13M3 6h1M3 12h1M3 18h1' },
  { id: 'reminders', label: 'Reminders & Alarms', also: 'timer clock wake', icon: 'M4 13a8 8 0 1 0 16 0a8 8 0 1 0-16 0M12 9v4l2 2M5 3L2 6M19 3l3 3' },
  { id: 'music', label: 'Music', also: 'songs player playlist spotify', icon: 'M9 18V5l12-2v13M3 18a3 3 0 1 0 6 0a3 3 0 1 0-6 0M15 16a3 3 0 1 0 6 0a3 3 0 1 0-6 0' },
  { id: 'notes', label: 'Notes', also: 'write', icon: 'M6 3h9l4 4v14H6zM9 12h7M9 16h7' },
  { id: 'expenses', label: 'Expenses', also: 'money spent spending rupees budget', icon: 'M6 4h12M6 9h12M9 4a4.5 4.5 0 0 1 0 9H6l8 7' },
  { id: 'mobile', label: 'Mobile Companion', also: 'phone android pair call sms', icon: 'M9 2h6a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2zM11 18h2' },
  { id: 'contacts', label: 'Contacts', also: 'people phone numbers email', icon: 'M5 8a4 4 0 1 0 8 0a4 4 0 1 0-8 0M2 21a7 7 0 0 1 14 0M16 4a4 4 0 0 1 0 8M22 21a7 7 0 0 0-4-6.3' },
  { id: 'routines', label: 'Routines', also: 'automation several steps', icon: 'M4 12a8 8 0 0 1 14-5.3M20 12a8 8 0 0 1-14 5.3M18 3v4h-4M6 21v-4h4' },
  { id: 'memory', label: 'Personal Memory', also: 'remember facts preferences', icon: 'M12 3a7 7 0 0 0-4 12.7V20h8v-4.3A7 7 0 0 0 12 3z' },
  { id: 'models', label: 'AI Models', also: 'engines llm gemma whisper speech voices download', icon: 'M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5' },
  { id: 'engines', label: 'Inference Engines', also: 'ollama llamacpp openvino', icon: 'M5 5h14v6H5zM5 13h14v6H5zM8 8h.01M8 16h.01' },
  { id: 'security', label: 'Security', also: 'permissions privacy devices alerts emergency stop', icon: 'M7 11h10a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-6a2 2 0 0 1 2-2zM8 11V7a4 4 0 0 1 8 0v4' },
  { id: 'tools', label: 'Tools & Permissions', also: 'weather web search news youtube spotify whatsapp apps', icon: 'M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7l8-4Z' },
  { id: 'system', label: 'System Resources', also: 'cpu ram memory gpu battery performance', icon: 'M4 19V9M10 19V5M16 19v-7M22 19H2' },
  { id: 'settings', label: 'Settings', also: 'theme dark light glass language ipad export erase data', icon: 'M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1' },
] as const

/** The engines' names as their makers write them. */
const ENGINES: Record<string, string> = { ollama: 'Ollama', llamacpp: 'llama.cpp', lmstudio: 'LM Studio', jan: 'Jan', gpt4all: 'GPT4All', localai: 'LocalAI', openvino: 'OpenVINO' }
export const engineName = (id: string) => ENGINES[id] ?? id

export type Page = (typeof PAGES)[number]['id']

/** Some entries of the menu hold two pages: the entry's name, and each page's name on its tab. */
export const TABS: Partial<Record<Page, { label: string; tabs: { id: Page; label: string }[] }>> = {
  models: { label: 'AI Models & Engines', tabs: [{ id: 'models', label: 'AI Models' }, { id: 'engines', label: 'Inference Engines' }] },
  security: { label: 'Security & Permissions', tabs: [{ id: 'security', label: 'Security' }, { id: 'tools', label: 'Tools & Permissions' }] },
  settings: { label: 'Settings', tabs: [{ id: 'settings', label: 'General' }, { id: 'system', label: 'System Resources' }] },
}

export const GROUPS: { title: string; pages: Page[] }[] = [
  { title: 'Everyday', pages: ['home', 'assistant', 'conversations', 'tasks', 'reminders', 'music', 'notes', 'expenses'] },
  { title: 'Connected', pages: ['mobile', 'contacts', 'routines'] },
  { title: 'System', pages: ['memory', 'models', 'security', 'settings'] },
]

export const pageOf = (id: Page) => PAGES.find((p) => p.id === id)!

/** The entry of the menu that a page belongs to, and that entry's name. */
export const entryOf = (id: Page): Page => GROUPS.flatMap((g) => g.pages).find((e) => TABS[e]?.tabs.some((t) => t.id === id)) ?? id
export const entryName = (entry: Page): string => TABS[entry]?.label ?? pageOf(entry).label

/** The page to open first: the one in the address, else Home. */
export const startPage = (hash: string): Page => PAGES.find((p) => p.id === hash.slice(1))?.id ?? 'home'

/**
 * Pages that fit what was typed, the best first: the start of a name, then words anywhere in it, then
 * other words for the page. `name` gives the label in the interface language; English always works too.
 */
export function findPages(typed: string, name: (label: string) => string): Page[] {
  const want = typed.trim().toLowerCase()
  if (!want) return []
  const words = want.split(/[\s&]+/)
  const has = (text: string) => words.every((w) => text.includes(w))
  const score = (p: (typeof PAGES)[number]) => {
    const names = [name(p.label), p.label].map((x) => x.toLowerCase())
    if (names.some((n) => n.startsWith(want))) return 0
    if (names.some(has)) return 1
    return has(`${names.join(' ')} ${p.also}`) ? 2 : 3
  }
  return PAGES.map((p) => ({ id: p.id, s: score(p) }))
    .filter((x) => x.s < 3)
    .sort((a, b) => a.s - b.s)
    .map((x) => x.id)
}
