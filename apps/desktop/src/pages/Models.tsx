import { useEffect, useState } from 'react'
import { api, fmtBytes, type ModelInfo, type ProviderInfo, type SpeechModel, type Status } from '../lib/api'
import { Empty, ErrorText, Section } from '../components/ui'
import { useT } from '../lib/i18n'
import { engineName } from '../lib/nav'

export function Models({ status, onChange }: { status: Status | null; onChange: () => void }) {
  const L = useT()
  const [models, setModels] = useState<ModelInfo[] | null>(null)
  const [speech, setSpeech] = useState<SpeechModel[] | null>(null)
  const [busy, setBusy] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)

  const load = () => {
    api.get<ModelInfo[]>('/api/models').then(setModels).catch((e) => setErr(e.message))
    api.get<SpeechModel[]>('/api/speech/models').then(setSpeech).catch((e) => setErr(e.message))
  }
  useEffect(load, [])
  // Poll while a download is running so progress is live.
  useEffect(() => {
    if (!speech?.some((m) => m.job && ['queued', 'downloading', 'verifying'].includes(m.job.status))) return
    const id = setInterval(load, 1500)
    return () => clearInterval(id)
  }, [speech])

  const act = async (key: string, fn: () => Promise<unknown>) => {
    setBusy(key)
    setErr(null)
    try {
      await fn()
      load()
      onChange()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(null)
    }
  }

  const isDefault = (m: ModelInfo) => status?.default_provider === m.provider && status?.default_model === m.id

  return (
    <div className="space-y-6">
      <ErrorText error={err} />
      <Section title={L('Language models')} subtitle={L('Installed in local inference engines. Download new Ollama models with `ollama pull <name>`.')}>
        {!models ? (
          <Empty>{L('Loading…')}</Empty>
        ) : models.length === 0 ? (
          <Empty>{L('No models found. Is Ollama running?')}</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-muted">
                <tr>
                  <th className="py-2 pr-3 font-medium">{L('Model')}</th>
                  <th className="pr-3 font-medium">{L('Engine')}</th>
                  <th className="pr-3 font-medium">{L('Params')}</th>
                  <th className="pr-3 font-medium">{L('Quant.')}</th>
                  <th className="pr-3 font-medium">{L('File size')}</th>
                  <th className="pr-3 font-medium">{L('RAM est.')}</th>
                  <th className="font-medium" />
                </tr>
              </thead>
              <tbody>
                {models.map((m) => (
                  <tr key={`${m.provider}/${m.id}`} className="border-t border-line">
                    <td className="py-2 pr-3">
                      <span className="font-medium">{m.id}</span>
                      {isDefault(m) && <span className="chip ml-2 border-teal/40 text-teal">{L('default')}</span>}
                      {m.loaded && <span className="chip ml-2 border-saffron/40 text-saffron">{L('loaded')}</span>}
                    </td>
                    <td className="pr-3 text-muted">{m.provider}</td>
                    <td className="pr-3">{m.parameters ?? '—'}</td>
                    <td className="pr-3">{m.quantization ?? '—'}</td>
                    <td className="pr-3">{fmtBytes(m.size_bytes)}</td>
                    <td className="pr-3 text-muted" title={L('File size + 20 % runtime overhead (context buffers). Estimate, not a measurement.')}>
                      {m.size_bytes ? `~${fmtBytes(m.size_bytes * 1.2)}` : '—'}
                    </td>
                    <td className="space-x-1 whitespace-nowrap text-right">
                      {!isDefault(m) && (
                        <button className="btn-ghost !py-1 text-xs" disabled={!!busy} onClick={() => act(`d${m.id}`, () => api.put('/api/models/default', { provider: m.provider, model: m.id }))}>
                          {L('Make default')}
                        </button>
                      )}
                      {m.loaded ? (
                        <button className="btn-ghost !py-1 text-xs" disabled={!!busy} onClick={() => act(`u${m.id}`, () => api.post('/api/models/unload', { provider: m.provider, model: m.id }))}>
                          {L('Unload')}
                        </button>
                      ) : (
                        <button className="btn-ghost !py-1 text-xs" disabled={!!busy} onClick={() => act(`l${m.id}`, () => api.post('/api/models/load', { provider: m.provider, model: m.id }))}>
                          {busy === `l${m.id}` ? L('Loading…') : L('Load')}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Section>

      <Section
        title={L('Speech models')}
        subtitle={L('Offline speech recognition (Whisper) and voices (Piper, VITS). Downloading needs internet once; files are verified with pinned checksums.')}
      >
        {!speech ? (
          <Empty>{L('Loading…')}</Empty>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {speech.map((m) => {
              const job = m.job
              const running = job && ['queued', 'downloading', 'verifying'].includes(job.status)
              return (
                <div key={m.id} className="rounded-xl border border-line bg-contrast/[0.02] p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-medium">{m.id}</p>
                      <p className="text-xs text-muted">
                        {[L(m.kind === 'stt' ? 'Speech recognition' : m.kind === 'sound' ? 'Everyday sounds' : 'Voice'), m.languages.join(', '), `${m.size_mb} MB`]
                          .filter(Boolean)
                          .join(' · ')}
                      </p>
                    </div>
                    {m.installed ? (
                      <span className="chip border-teal/40 text-teal">{L('installed')}</span>
                    ) : running ? (
                      <span className="chip">{L(job!.status)}</span>
                    ) : null}
                  </div>
                  <p className="mt-2 text-xs text-muted">{m.notes}</p>
                  <p className={`mt-1 text-xs ${m.redistributable ? 'text-subtle' : 'text-saffron'}`}>
                    {L('Licence:')} {m.license}
                    {!m.redistributable && ` — ${L('personal use; not bundled in releases')}`}
                  </p>
                  {running && (
                    <div className="mt-2 h-1.5 overflow-hidden rounded bg-contrast/10" role="progressbar" aria-valuenow={Math.round(job!.progress * 100)}>
                      <div className="h-full bg-fg transition-all" style={{ width: `${job!.progress * 100}%` }} />
                    </div>
                  )}
                  {job?.status === 'error' && <p className="mt-1 text-xs text-kumkum">{job.error}</p>}
                  <div className="mt-3 flex gap-2">
                    {!m.installed && !running && m.install === 'convert' && (
                      <span className="text-xs text-subtle">{L('Installed by a conversion script: see the notes above.')}</span>
                    )}
                    {!m.installed && !running && m.install !== 'convert' && (
                      <button className="btn-ghost !py-1 text-xs" onClick={() => act(m.id, () => api.post(`/api/speech/models/${m.id}/download`))}>
                        {L('Download ({n} MB)', { n: m.size_mb })}
                      </button>
                    )}
                    {running && (
                      <button className="btn-ghost !py-1 text-xs" onClick={() => act(m.id, () => api.post(`/api/speech/models/${m.id}/cancel`))}>
                        {L('Cancel')}
                      </button>
                    )}
                    {m.installed && (
                      <button
                        className="btn-danger !py-1 text-xs"
                        onClick={() => confirm(L('Delete {id} from this computer?', { id: m.id })) && act(m.id, () => api.del(`/api/speech/models/${m.id}?confirm=true`))}
                      >
                        {L('Delete')}
                      </button>
                    )}
                    {m.installed && m.kind === 'tts' && (
                      <button
                        className="btn-ghost !py-1 text-xs"
                        onClick={async () => {
                          const sample = { te: 'నమస్తే, నేను కొచ్చెర్ల.', hi: 'नमस्ते, मैं कोचेर्ला हूँ।', en: 'Hello, I am Kocherla.' }[m.languages[0]] ?? 'Hello'
                          const res = await fetch('/api/speech/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text: sample, voice: m.id }) })
                          if (res.ok) void new Audio(URL.createObjectURL(await res.blob())).play()
                        }}
                      >
                        {L('Preview')}
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </Section>
    </div>
  )
}

export function Engines() {
  const L = useT()
  const [providers, setProviders] = useState<ProviderInfo[] | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const load = (refresh = false) =>
    api.get<ProviderInfo[]>(`/api/providers${refresh ? '?refresh=true' : ''}`).then(setProviders).catch((e) => setErr(e.message))
  useEffect(() => {
    void load()
  }, [])
  return (
    <Section
      title={L('Inference engines')}
      subtitle={L('All engines are local (loopback only). KOCHERLA never falls back to a cloud API.')}
      action={
        <button className="btn-ghost text-xs" onClick={() => load(true)}>
          {L('Re-check')}
        </button>
      }
    >
      <ErrorText error={err} />
      {!providers ? (
        <Empty>{L('Checking engines…')}</Empty>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {providers.map((p) => (
            <div key={p.name} className="rounded-xl border border-line bg-contrast/[0.02] p-3">
              <div className="flex items-center justify-between">
                <p className="font-medium">{engineName(p.name)}</p>
                <span className={`chip ${p.health.available ? 'border-teal/40 text-teal' : 'text-subtle'}`}>
                  <span className={`size-1.5 rounded-full ${p.health.available ? 'bg-teal' : 'bg-subtle'}`} />
                  {p.health.available ? `${L('running')}${p.health.version ? ` ${p.health.version}` : ''}` : p.health.starting ? L('Loading…') : L('not running')}
                </span>
              </div>
              <p className="mt-1 text-xs text-muted">{p.capabilities.notes}</p>
              {!p.health.available && <p className="mt-1 text-xs text-subtle wrap-anywhere">{p.health.detail}</p>}
              <div className="mt-2 flex flex-wrap gap-1">
                {(['streaming', 'load_unload', 'cancel', 'metrics', 'embeddings'] as const).map((k) => (
                  <span key={k} className={`chip ${p.capabilities[k] ? '' : 'line-through opacity-40'}`}>
                    {k.replace('_', '/')}
                  </span>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </Section>
  )
}
