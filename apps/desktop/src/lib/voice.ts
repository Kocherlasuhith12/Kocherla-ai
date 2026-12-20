// Browser side of the voice pipeline: microphone capture (16 kHz PCM via an
// AudioWorklet), the /ws/voice protocol, and gapless playback of TTS audio.
// The microphone is opened only by an explicit user action (start()) and is
// fully released by stop().

export type VoiceState = 'off' | 'idle' | 'listening' | 'thinking' | 'speaking'

export interface VoiceEvent {
  type: string
  [k: string]: unknown
}

const WORKLET = `
class PcmCapture extends AudioWorkletProcessor {
  constructor() { super(); this.buf = new Int16Array(512); this.n = 0; this.sum = 0; }
  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    for (let i = 0; i < ch.length; i++) {
      const s = Math.max(-1, Math.min(1, ch[i]));
      this.sum += s * s;
      this.buf[this.n++] = s < 0 ? s * 0x8000 : s * 0x7fff;
      if (this.n === 512) {
        this.port.postMessage({ pcm: this.buf.buffer, rms: Math.sqrt(this.sum / 512) }, [this.buf.buffer]);
        this.buf = new Int16Array(512); this.n = 0; this.sum = 0;
      }
    }
    return true;
  }
}
registerProcessor('pcm-capture', PcmCapture);
`

export interface VoiceOptions {
  inputDeviceId?: string
  outputDeviceId?: string
  onEvent: (e: VoiceEvent) => void
  onLevel?: (rms: number) => void
  onMicChange?: (on: boolean) => void
}

export class VoiceClient {
  private ws: WebSocket | null = null
  private micCtx: AudioContext | null = null
  private stream: MediaStream | null = null
  private node: AudioWorkletNode | null = null
  private playCtx: AudioContext | null = null
  private playing = new Set<AudioBufferSourceNode>()
  private nextTime = 0
  private lastSeq = 0
  private pttHeld = false
  state: VoiceState = 'off'
  wakeEnabled = true
  private opts: VoiceOptions

  constructor(opts: VoiceOptions) {
    this.opts = opts
  }

  get connected() {
    return this.ws?.readyState === WebSocket.OPEN
  }

  async connect(): Promise<void> {
    if (this.connected) return
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${location.host}/ws/voice`)
    ws.binaryType = 'arraybuffer'
    this.ws = ws
    await new Promise<void>((resolve, reject) => {
      ws.onopen = () => resolve()
      ws.onerror = () => reject(new Error('Cannot connect to the local KOCHERLA service'))
    })
    ws.onmessage = (m) => this.onMessage(m)
    ws.onclose = () => {
      this.opts.onEvent({ type: 'disconnected' })
      this.state = 'off'
    }
  }

  /** Opens the microphone. Must be called from a user gesture. */
  async startMic(): Promise<void> {
    await this.connect()
    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        deviceId: this.opts.inputDeviceId ? { exact: this.opts.inputDeviceId } : undefined,
        channelCount: 1,
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
      },
    })
    // A 16 kHz context makes the browser resample the mic for us.
    this.micCtx = new AudioContext({ sampleRate: 16000 })
    const url = URL.createObjectURL(new Blob([WORKLET], { type: 'application/javascript' }))
    await this.micCtx.audioWorklet.addModule(url)
    URL.revokeObjectURL(url)
    const src = this.micCtx.createMediaStreamSource(this.stream)
    this.node = new AudioWorkletNode(this.micCtx, 'pcm-capture')
    this.node.port.onmessage = (e) => {
      this.opts.onLevel?.(e.data.rms)
      if (this.shouldStream()) this.ws?.send(e.data.pcm)
    }
    src.connect(this.node)
    this.opts.onMicChange?.(true)
  }

  stopMic(): void {
    this.node?.disconnect()
    this.node = null
    this.stream?.getTracks().forEach((t) => t.stop())
    this.stream = null
    void this.micCtx?.close()
    this.micCtx = null
    this.opts.onMicChange?.(false)
    this.opts.onLevel?.(0)
  }

  get micOn() {
    return this.stream !== null
  }

  // Audio leaves the browser only while it can matter: when the wake word is
  // enabled, during a conversation turn (for follow-ups / barge-in), or while
  // push-to-talk is held.
  private shouldStream(): boolean {
    if (!this.connected) return false
    if (this.pttHeld) return true
    if (this.state === 'listening' || this.state === 'speaking') return true
    return this.state === 'idle' && this.wakeEnabled
  }

  send(msg: object) {
    if (this.connected) this.ws!.send(JSON.stringify(msg))
  }

  configure(cfg: Record<string, unknown>) {
    if (typeof cfg.wake_enabled === 'boolean') this.wakeEnabled = cfg.wake_enabled
    this.send({ type: 'config', ...cfg })
  }

  pttStart() {
    this.stopPlayback()
    this.pttHeld = true
    this.send({ type: 'ptt_start' })
  }

  pttEnd() {
    if (!this.pttHeld) return
    this.pttHeld = false
    this.send({ type: 'ptt_end' })
  }

  sendText(text: string) {
    this.stopPlayback()
    this.send({ type: 'text', text })
  }

  interrupt() {
    this.stopPlayback()
    this.send({ type: 'interrupt' })
  }

  async setOutputDevice(id: string) {
    this.opts.outputDeviceId = id
    const ctx = this.playCtx as (AudioContext & { setSinkId?: (id: string) => Promise<void> }) | null
    if (ctx?.setSinkId) await ctx.setSinkId(id)
  }

  private ensurePlayCtx(): AudioContext {
    if (!this.playCtx) {
      this.playCtx = new AudioContext()
      const ctx = this.playCtx as AudioContext & { setSinkId?: (id: string) => Promise<void> }
      if (this.opts.outputDeviceId && ctx.setSinkId) void ctx.setSinkId(this.opts.outputDeviceId)
    }
    return this.playCtx
  }

  private playChunk(buf: ArrayBuffer) {
    const view = new DataView(buf)
    const magic = String.fromCharCode(view.getUint8(0), view.getUint8(1), view.getUint8(2), view.getUint8(3))
    if (magic !== 'KAUD') return
    const seq = view.getUint32(4, true)
    const rate = view.getUint32(8, true)
    const pcm = new Int16Array(buf, 12)
    const ctx = this.ensurePlayCtx()
    const audio = ctx.createBuffer(1, pcm.length, rate)
    const ch = audio.getChannelData(0)
    for (let i = 0; i < pcm.length; i++) ch[i] = pcm[i] / 32768
    const src = ctx.createBufferSource()
    src.buffer = audio
    src.connect(ctx.destination)
    const start = Math.max(ctx.currentTime + 0.03, this.nextTime)
    src.start(start)
    this.nextTime = start + audio.duration
    this.lastSeq = seq
    this.playing.add(src)
    src.onended = () => {
      this.playing.delete(src)
      if (this.playing.size === 0) this.send({ type: 'playback_done', seq: this.lastSeq })
    }
  }

  stopPlayback() {
    for (const s of this.playing) {
      s.onended = null
      try {
        s.stop()
      } catch {
        /* already stopped */
      }
    }
    this.playing.clear()
    this.nextTime = 0
  }

  private onMessage(m: MessageEvent) {
    if (m.data instanceof ArrayBuffer) {
      this.playChunk(m.data)
      return
    }
    const e = JSON.parse(m.data) as VoiceEvent
    if (e.type === 'state') this.state = e.state as VoiceState
    if (e.type === 'interrupted') this.stopPlayback()
    this.opts.onEvent(e)
  }

  close() {
    this.stopMic()
    this.stopPlayback()
    this.ws?.close()
    this.ws = null
    void this.playCtx?.close()
    this.playCtx = null
    this.state = 'off'
  }
}
