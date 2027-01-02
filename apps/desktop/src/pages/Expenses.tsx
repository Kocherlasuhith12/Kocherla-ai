import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import { Empty, ErrorText, Section } from '../components/ui'
import { Segmented } from '../components/Segmented'
import { LOCALE, useFmt, useLang, useT } from '../lib/i18n'

/** As in backend/expenses/items.py. */
const CATEGORIES: Record<string, string> = {
  food: 'Food', groceries: 'Groceries', travel: 'Travel', bills: 'Bills', home: 'House', shopping: 'Shopping',
  health: 'Health', personal: 'Personal care', education: 'Education', entertainment: 'Entertainment', gifts: 'Gifts and donations', other: 'Other',
}
const PERIODS = [
  { id: 'today', label: 'Today', spent: 'spent today' },
  { id: 'this_week', label: 'This week', spent: 'spent this week' },
  { id: 'this_month', label: 'This month', spent: 'spent this month' },
  { id: 'last_month', label: 'Last month', spent: 'spent last month' },
  { id: 'this_year', label: 'This year', spent: 'spent this year' },
] as const
type Period = (typeof PERIODS)[number]['id']
interface Expense {
  id: string
  amount: number
  category: string
  what: string
  spent_at: number
}
interface Spent {
  total: number
  count: number
  by: { category: string; amount: number }[]
  expenses: Expense[]
}

export function ExpensesPage() {
  const L = useT()
  const f = useFmt()
  const lang = useLang()
  const [period, setPeriod] = useState<Period>('this_month')
  const [spent, setSpent] = useState<Spent | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [amount, setAmount] = useState('')
  const [what, setWhat] = useState('')
  const [known, setKnown] = useState('other') // the category of what was typed: "petrol" is travel
  const [picked, setPicked] = useState('') // or the one that was chosen by hand
  const category = picked || known
  const typed = Number(amount.replace(/[₹,\s]/g, '')) // "1,200"
  const shown = useRef(period)
  const load = useCallback(async (of: Period) => {
    const s = await api.get<Spent>(`/api/expenses?period=${of}`)
    if (shown.current === of) setSpent(s)
  }, [])
  useEffect(() => {
    shown.current = period
    const now = () => void load(period).catch((e) => setErr(e.message))
    now()
    const poll = setInterval(() => document.hidden || now(), 5000) // expenses are told by voice as well
    return () => clearInterval(poll)
  }, [period, load])
  useEffect(() => {
    if (!what.trim()) return setKnown('other')
    let live = true
    const timer = setTimeout(
      () =>
        void api
          .get<{ category: string }>(`/api/expenses/category?what=${encodeURIComponent(what)}`)
          .then((r) => live && setKnown(r.category))
          .catch(() => {}), // saving finds it again
      250,
    )
    return () => {
      live = false
      clearTimeout(timer)
    }
  }, [what])
  const rupees = (n: number) => n.toLocaleString(LOCALE[lang].replace('en-US', 'en-IN'), { style: 'currency', currency: 'INR', maximumFractionDigits: n % 1 ? 2 : 0 })
  const run = async (fn: () => Promise<unknown>) => {
    try {
      setErr(null)
      await fn()
      await load(period)
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }
  const most = Math.max(1, ...(spent?.by.map((b) => b.amount) ?? []))
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
      <div className="min-w-0 space-y-4">
        <section className="panel p-5">
          <Segmented label={L('Time')} value={period} options={PERIODS.map((p) => ({ id: p.id, label: L(p.label) }))} onChange={setPeriod} />
          <ErrorText error={err} />
          <div className="mt-5 grid gap-x-10 gap-y-6 md:grid-cols-[minmax(200px,1fr)_2.4fr] md:items-center">
            <div>
              <p className="text-[44px] font-semibold leading-none tracking-[-0.04em]">{spent ? rupees(spent.total) : '…'}</p>
              <p className="mt-2.5 text-sm text-muted">{L(PERIODS.find((p) => p.id === period)!.spent)}</p>
              {spent && <p className="text-sm text-subtle">{spent.count === 1 ? L('1 expense') : L('{n} expenses', { n: spent.count })}</p>}
            </div>
            {spent && spent.by.length > 0 && (
              <ul className="grid grid-cols-[auto_1fr_auto] items-center gap-x-4 gap-y-2.5 text-sm" aria-label={L('By category')}>
                {spent.by.map((b) => (
                  <li key={b.category} className="contents">
                    <span>{L(CATEGORIES[b.category] ?? b.category)}</span>
                    <span className="h-2.5" aria-hidden>
                      <span className="block h-full min-w-[3px] rounded-r-[4px] bg-fg" style={{ width: `${(b.amount / most) * 100}%` }} />
                    </span>
                    <span className="text-right tabular-nums text-muted">{rupees(b.amount)}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>

        <Section title={L('Every expense')} subtitle={L('Stored only on this device.')}>
          <form
            className="mb-3 flex flex-wrap gap-2"
            onSubmit={(e) => {
              e.preventDefault()
              void run(async () => {
                await api.post('/api/expenses', { amount: typed, what, category: picked })
                setAmount('')
                setWhat('')
                setPicked('')
              })
            }}
          >
            <input className="input !w-32" inputMode="decimal" placeholder={L('₹ Amount')} value={amount} onChange={(e) => setAmount(e.target.value)} aria-label={L('Amount in rupees')} />
            <input className="input indic min-w-40 flex-1" maxLength={80} placeholder={L('For what, e.g. petrol')} value={what} onChange={(e) => setWhat(e.target.value)} aria-label={L('For what')} />
            <select className="input !w-44" value={category} onChange={(e) => setPicked(e.target.value)} aria-label={L('Category')}>
              {Object.entries(CATEGORIES).map(([id, name]) => (
                <option key={id} value={id}>
                  {L(name)}
                </option>
              ))}
            </select>
            <button className="btn-primary" disabled={!(typed >= 0.01)}>
              {L('Add')}
            </button>
          </form>
          {!spent ? (
            <Empty>{L('Loading…')}</Empty>
          ) : !spent.count ? (
            <Empty>{L('Nothing spent here yet. Add it above, or say “I spent 500 on petrol”.')}</Empty>
          ) : (
            <ul>
              {spent.expenses.map((e) => (
                <li key={e.id} className="group flex min-h-[52px] items-center gap-3 border-t border-line py-1.5">
                  <div className="min-w-0 flex-1">
                    <p className="indic text-sm first-letter:uppercase">{e.what || L(CATEGORIES[e.category])}</p>
                    <p className="text-[11px] text-subtle">
                      {f.date(e.spent_at)} · {L(CATEGORIES[e.category] ?? e.category)}
                    </p>
                  </div>
                  <button className="btn-danger !px-2 !py-1 text-xs opacity-0 transition focus-visible:opacity-100 group-hover:opacity-100 pointer-coarse:opacity-100" onClick={() => confirm(L('Delete “{text}”?', { text: e.what || L(CATEGORIES[e.category]) })) && run(() => api.del(`/api/expenses/${e.id}`))}>
                    {L('Delete')}
                  </button>
                  <span className="text-[15px] font-medium tabular-nums">{rupees(e.amount)}</span>
                </li>
              ))}
            </ul>
          )}
        </Section>
      </div>

      <Section title={L('Say it')} subtitle={L('Expenses work by voice in all three languages.')}>
        <dl className="space-y-3 text-sm">
          {TIPS.map(([name, examples]) => (
            <div key={name}>
              <dt className="label mb-1">{L(name)}</dt>
              {examples.map((x) => (
                <dd key={x} className="indic text-muted">
                  “{x}”
                </dd>
              ))}
            </div>
          ))}
        </dl>
        <p className="mt-4 text-[11px] text-subtle">{L('Deleting by voice always asks first.')}</p>
      </Section>
    </div>
  )
}

const TIPS: [string, string[]][] = [
  ['Add', ['I spent 500 on petrol', 'పెట్రోల్‌కి 500', 'auto ke 80 diye']],
  ['Ask', ['how much did I spend this month', 'ఈ వారం ఎంత ఖర్చు చేశాను', 'how much did I spend on food this week']],
  ['Change', ['change the last expense to 450']],
  ['Delete', ['delete the last expense']],
]
