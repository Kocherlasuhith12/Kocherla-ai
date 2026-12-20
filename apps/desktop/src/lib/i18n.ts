// UI labels in the three supported languages. Model output is never translated here.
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
