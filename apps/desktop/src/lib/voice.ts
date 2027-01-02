// Browser side of the voice pipeline: microphone capture (16 kHz PCM via an
// AudioWorklet), the /ws/voice protocol, and gapless playback of TTS audio.
// The microphone is opened only by an explicit user action (start()) and is
// fully released by stop().

import { playEffect, type Effect } from './sfx'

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

/**
 * Sound Sense: the room as it is goes to /ws/sounds, for the doorbell, the cooker and the fan; the voice's own stream has
 * its background taken out. `lost`: the microphone or the service went away.
 */
async function sendRoom(over: AbortSignal, lost: () => void, deviceId?: string): Promise<void> {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      deviceId: deviceId ? { exact: deviceId } : undefined,
      channelCount: 1,
      echoCancellation: false,
      noiseSuppression: false,
      autoGainControl: false,
    },
  })
  const ctx = new AudioContext({ sampleRate: 16000 })
  const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/sounds`)
  const end = () => {
    stream.getTracks().forEach((t) => t.stop())
    void ctx.close()
    ws.close()
  }
  if (over.aborted) return end()
  over.addEventListener('abort', end)
  ws.onclose = lost
  stream.getTracks().forEach((t) => (t.onended = lost))
  const url = URL.createObjectURL(new Blob([WORKLET], { type: 'application/javascript' }))
  await ctx.audioWorklet.addModule(url)
  URL.revokeObjectURL(url)
  if (over.aborted) return
  const node = new AudioWorkletNode(ctx, 'pcm-capture')
  const half = new Int16Array(16 * 512) // about half a second at a time
  let n = 0
  node.port.onmessage = (e) => {
    half.set(new Int16Array(e.data.pcm), n)
    n = (n + 512) % half.length
    if (n === 0 && ws.readyState === WebSocket.OPEN) ws.send(half)
  }
  ctx.createMediaStreamSource(stream).connect(node)
}

/** KOCHERLA's desktop app, whose overlay window is always there; otherwise an ordinary browser. */
export const inApp = '__TAURI_INTERNALS__' in window

export interface VoiceOptions {
  inputDeviceId?: string
  outputDeviceId?: string
  hearsRoom?: boolean // the window that listens for Sound Sense
  onRoomChange?: (on: boolean) => void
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
  private analyser: AnalyserNode | null = null
  private levelBuf: Float32Array<ArrayBuffer> | null = null
  private playing = new Set<AudioBufferSourceNode>()
  private nextTime = 0
  private holdUntil = 0 // performance.now(): no reply audio starts before this (the wake intro, a sound effect)
  private endEffect: (() => void) | null = null
  private lastSeq = 0
  private pttHeld = false
  private soundSense = false // it is on
  private room: AbortController | null = null // the room's sound is being sent
  state: VoiceState = 'off'
  wakeEnabled = true
  private opts: VoiceOptions
  private closed = false
  private connecting: Promise<void> | null = null
  private retryMs = 1000
  private retryTimer: ReturnType<typeof setTimeout> | null = null

  constructor(opts: VoiceOptions) {
    this.opts = opts
  }

  get connected() {
    return this.ws?.readyState === WebSocket.OPEN
  }

  /**
   * Opens the voice WebSocket. If it drops (backend restart, auto-reload), it
   * reconnects by itself with backoff until close() is called.
   */
  connect(): Promise<void> {
    if (this.closed) return Promise.reject(new Error('Voice client was closed'))
    if (this.connected) return Promise.resolve()
    if (this.connecting) return this.connecting
    const proto = location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${location.host}/ws/voice`)
    ws.binaryType = 'arraybuffer'
    this.ws = ws
    this.connecting = new Promise<void>((resolve, reject) => {
      ws.onopen = () => {
        this.connecting = null
        this.retryMs = 1000
        ws.onmessage = (m) => this.onMessage(m)
        ws.onclose = () => this.onDrop(ws)
        this.state = 'idle' // a new server session starts idle
        if (this.micOn) this.send({ type: 'mic', on: true })
        this.opts.onEvent({ type: 'connected' })
        resolve()
      }
      ws.onerror = () => {
        this.connecting = null
        if (this.ws === ws) this.ws = null
        this.scheduleReconnect()
        reject(new Error('Cannot connect to the local KOCHERLA service'))
      }
    })
    return this.connecting
  }

  private onDrop(ws: WebSocket) {
    if (this.closed || this.ws !== ws) return // closed on purpose, or replaced
    this.ws = null
    this.state = 'off'
    this.pttHeld = false
    this.stopPlayback()
    this.followRoom()
    this.opts.onEvent({ type: 'disconnected' })
    this.scheduleReconnect()
  }

  private scheduleReconnect() {
    if (this.closed || this.retryTimer) return
    const wait = this.retryMs
    this.retryMs = Math.min(this.retryMs * 2, 5000)
    this.retryTimer = setTimeout(() => {
      this.retryTimer = null
      this.connect().catch(() => {}) // a failure schedules the next attempt
    }, wait)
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
    this.send({ type: 'mic', on: true })
    this.opts.onMicChange?.(true)
  }

  /** Sends the room's sound as long as Sound Sense is on, also while the voice's microphone is off. */
  private followRoom() {
    const want = !!this.opts.hearsRoom && this.soundSense && this.connected
    if (want === !!this.room) return
    this.opts.onRoomChange?.(want)
    if (!want) {
      const room = this.room!
      this.room = null
      room.abort()
      return
    }
    const room = (this.room = new AbortController())
    const lost = () => {
      if (this.room !== room) return // ended on purpose
      this.room = null
      room.abort()
      this.opts.onRoomChange?.(false)
      setTimeout(() => this.followRoom(), 10000) // the microphone was unplugged, or the computer slept
    }
    sendRoom(room.signal, lost, this.opts.inputDeviceId).catch(lost)
  }

  /** Also ends "awake": without the microphone it cannot listen on. */
  stopMic(): void {
    if (this.stream) this.send({ type: 'mic', on: false })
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

  /** `file`: a file the question is about ({name, text, cut}). */
  sendText(text: string, file?: object | null) {
    this.stopPlayback()
    this.send({ type: 'text', text, ...(file && { file }) })
  }

  /** Keep reply audio from starting during the next `seconds` (the wake intro is playing). */
  holdPlayback(seconds: number) {
    this.holdUntil = Math.max(this.holdUntil, performance.now() + seconds * 1000)
  }

  /** The wake intro finished: tell the session, which then opens the listening window. */
  soundDone() {
    this.send({ type: 'playback_done', seq: this.lastSeq })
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
      // Measures the assistant's voice for the on-screen waves; the audio itself is unchanged.
      this.analyser = ctx.createAnalyser()
      this.analyser.fftSize = 512
      this.levelBuf = new Float32Array(this.analyser.fftSize)
      this.analyser.connect(ctx.destination)
    }
    return this.playCtx
  }

  /** Loudness (RMS, 0..1) of the assistant's voice being played right now. */
  outputLevel(): number {
    if (!this.analyser || !this.levelBuf || this.playing.size === 0) return 0
    this.analyser.getFloatTimeDomainData(this.levelBuf)
    let sum = 0
    for (const v of this.levelBuf) sum += v * v
    return Math.sqrt(sum / this.levelBuf.length)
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
    src.connect(this.analyser ?? ctx.destination)
    const hold = Math.max(0, (this.holdUntil - performance.now()) / 1000)
    const start = Math.max(ctx.currentTime + 0.03 + hold, this.nextTime)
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
    if (this.endEffect) {
      this.endEffect()
      this.endEffect = null
      this.holdUntil = 0
    }
  }

  private onMessage(m: MessageEvent) {
    if (m.data instanceof ArrayBuffer) {
      this.playChunk(m.data)
      return
    }
    const e = JSON.parse(m.data) as VoiceEvent
    if (e.type === 'state') this.state = e.state as VoiceState
    if (e.type === 'interrupted') this.stopPlayback()
    if (e.type === 'effect') {
      const sound = playEffect(e.name as Effect, e.plain === true)
      this.endEffect = sound.stop
      this.holdPlayback(sound.voice)
    }
    if (e.type === 'sounds') {
      this.soundSense = !!e.on
      this.followRoom()
    }
    this.opts.onEvent(e)
  }

  close() {
    this.closed = true
    if (this.retryTimer) clearTimeout(this.retryTimer)
    this.retryTimer = null
    this.stopMic()
    this.stopPlayback()
    const ws = this.ws
    this.ws = null
    if (ws) {
      ws.onclose = null
      ws.onerror = null
      // Closing while still CONNECTING makes the browser log an error; close once it opens.
      if (ws.readyState === WebSocket.CONNECTING) ws.onopen = () => ws.close()
      else ws.close()
    }
    this.followRoom()
    void this.playCtx?.close()
    this.playCtx = null
    this.analyser = null
    this.state = 'off'
  }
}
