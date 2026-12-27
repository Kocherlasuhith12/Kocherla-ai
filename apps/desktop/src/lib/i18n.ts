// UI labels in the three supported languages. Model output is never translated here.
import { createContext, useCallback, useContext } from 'react'
import { STRINGS } from './strings'

export type UiLang = 'en' | 'te' | 'hi'

const S = {
  tagline: { en: 'Your Language. Your Intelligence. Your Privacy.', te: 'మీ భాష. మీ మేధస్సు. మీ గోప్యత.', hi: 'आपकी भाषा. आपकी बुद्धि. आपकी निजता.' },
  off: { en: 'Assistant is off', te: 'అసిస్టెంట్ ఆఫ్‌లో ఉంది', hi: 'असिस्टेंट बंद है' },
  idle_wake: { en: 'Say “Hey Kocherla”', te: '“హే కొచ్చెర్ల” అని చెప్పండి', hi: '“हे कोचेर्ला” कहिए' },
  idle_ptt: { en: 'Hold Space or the mic button to talk', te: 'మాట్లాడటానికి Space నొక్కి పట్టుకోండి', hi: 'बोलने के लिए Space दबाए रखें' },
  listening: { en: 'Listening…', te: 'వింటున్నాను…', hi: 'सुन रहे हैं…' },
  thinking: { en: 'Thinking…', te: 'ఆలోచిస్తున్నాను…', hi: 'सोच रहे हैं…' },
  speaking: { en: 'Speaking — talk to interrupt', te: 'మాట్లాడుతున్నాను — ఆపడానికి మాట్లాడండి', hi: 'जवाब दे रहे हैं — रोकने के लिए बोलिए' },
  start: { en: 'Start assistant', te: 'అసిస్టెంట్ ప్రారంభించండి', hi: 'असिस्टेंट शुरू करें' },
  stop: { en: 'Turn off microphone', te: 'మైక్ ఆఫ్ చేయండి', hi: 'माइक बंद करें' },
  type_here: { en: 'Type a message instead…', te: 'ఇక్కడ టైప్ చేయండి…', hi: 'यहाँ टाइप करें…' },
  mic_on: { en: 'Microphone on', te: 'మైక్ ఆన్‌లో ఉంది', hi: 'माइक चालू है' },
} as const

export type Key = keyof typeof S
export const t = (k: Key, lang: UiLang) => S[k][lang]

type Vars = Record<string, string | number>

/** Translate an English UI string. Unknown strings stay in English. `{name}` placeholders are filled from vars. */
export function tr(en: string, lang: UiLang, vars?: Vars): string {
  let s = en
  if (lang !== 'en') {
    const row = STRINGS[en]
    if (row) s = row[lang === 'te' ? 0 : 1]
    else if (import.meta.env.DEV) console.warn(`[i18n] no ${lang} text for: ${en}`)
  }
  return vars ? s.replace(/\{(\w+)\}/g, (m, k: string) => (k in vars ? String(vars[k]) : m)) : s
}

const LangContext = createContext<UiLang>('en')
export const LangProvider = LangContext.Provider
export const useLang = () => useContext(LangContext)

/** `const L = useT()` then `L('Delete')` or `L('{n} open', { n: 3 })`. */
export function useT() {
  const lang = useLang()
  return useCallback((en: string, vars?: Vars) => tr(en, lang, vars), [lang])
}

export const LOCALE: Record<UiLang, string> = { en: 'en-IN', te: 'te-IN', hi: 'hi-IN' }

/** Date/time formatting in the interface language. */
export function useFmt() {
  const lang = useLang()
  const L = useT()
  return {
    dateTime: (ts: number) => new Date(ts * 1000).toLocaleString(LOCALE[lang], { dateStyle: 'medium', timeStyle: 'short' }),
    time: (ts: number) => new Date(ts * 1000).toLocaleTimeString(LOCALE[lang], { hour: 'numeric', minute: '2-digit' }),
    date: (ts: number) => new Date(ts * 1000).toLocaleDateString(LOCALE[lang], { weekday: 'short', day: 'numeric', month: 'short' }),
    ago: (ts: number) => {
      const s = Date.now() / 1000 - ts
      if (s < 60) return L('just now')
      if (s < 3600) return L('{n} min ago', { n: Math.floor(s / 60) })
      if (s < 86400) return L('{n} h ago', { n: Math.floor(s / 3600) })
      if (s < 7 * 86400) return L('{n} d ago', { n: Math.floor(s / 86400) })
      return new Date(ts * 1000).toLocaleDateString(LOCALE[lang])
    },
    /** "in 5 min", "in 2 h 10 min", "in 3 d" */
    until: (ts: number) => {
      const s = Math.max(0, ts - Date.now() / 1000)
      if (s < 60) return L('in {n} s', { n: Math.ceil(s) })
      const m = Math.round(s / 60)
      if (m < 60) return L('in {n} min', { n: m })
      const h = Math.floor(m / 60)
      if (h < 24) return m % 60 ? L('in {h} h {m} min', { h, m: m % 60 }) : L('in {n} h', { n: h })
      return L('in {n} d', { n: Math.round(h / 24) })
    },
  }
}
