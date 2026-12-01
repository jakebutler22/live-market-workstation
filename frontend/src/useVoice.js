import { onBeforeUnmount, ref, shallowRef } from 'vue'

export function useVoice() {
  const state = ref('idle')
  const error = ref('')
  const muted = ref(false)
  const level = ref(0)
  const seconds = ref(0)
  const transcript = shallowRef([])
  let context, stream, source, worklet, silentGain, socket, limitTimer, clockTimer, setupTimer
  let session = 0, ready = false, nextPlayback = 0, turn = 0
  const playing = new Set()
  const active = () => ['connecting', 'listening', 'responding', 'muted'].includes(state.value)

  function clearPlayback() {
    for (const node of playing) { node.onended = null; try { node.stop() } catch { /* Already stopped. */ } node.disconnect() }
    playing.clear()
    nextPlayback = context?.currentTime || 0
  }
  function stop(reason = 'ended') {
    session++
    clearTimeout(limitTimer); clearTimeout(setupTimer); clearInterval(clockTimer)
    ready = false
    if (socket) {
      socket.onopen = socket.onmessage = socket.onerror = socket.onclose = null
      if (socket.readyState === WebSocket.OPEN) socket.send(JSON.stringify({ type: 'stop' }))
      socket.close(); socket = null
    }
    if (worklet) { worklet.onprocessorerror = null; worklet.port.onmessage = null; worklet.port.close(); worklet.disconnect(); worklet = null }
    source?.disconnect(); source = null
    silentGain?.disconnect(); silentGain = null
    stream?.getTracks().forEach(track => track.stop()); stream = null
    clearPlayback()
    if (context) { context.close().catch(() => {}); context = null }
    level.value = 0; muted.value = false
    state.value = reason
  }
  function fail(message) { error.value = message; stop('error') }
  function addTranscript(role, text) {
    if (!text) return
    const items = transcript.value.slice()
    const last = items.at(-1)
    const bounded = String(text).slice(0, 2000)
    if (last?.role === role && last.turn === turn) {
      last.text = bounded.startsWith(last.text) ? bounded : last.text.endsWith(bounded) ? last.text : (last.text + bounded).slice(-4000)
    } else items.push({ role, text: bounded, turn, id: `${Date.now()}-${items.length}` })
    transcript.value = items.slice(-20)
  }
  function playback(data, mimeType = 'audio/pcm;rate=24000') {
    if (!context || !mimeType.startsWith('audio/pcm')) throw new Error('The live provider returned an unsupported audio format.')
    const binary = atob(data)
    if (!binary.length || binary.length % 2 || binary.length > 1_000_000) throw new Error('The live provider returned an invalid audio packet.')
    const bytes = Uint8Array.from(binary, character => character.charCodeAt(0))
    const view = new DataView(bytes.buffer)
    const rate = Number(mimeType.match(/rate=(\d+)/)?.[1] || 24000)
    if (rate < 8000 || rate > 48000) throw new Error('The live provider returned an unsupported audio sample rate.')
    if (nextPlayback - context.currentTime > 8) throw new Error('Audio playback fell behind. The session has stopped; start a new session to continue.')
    const buffer = context.createBuffer(1, bytes.length / 2, rate)
    const channel = buffer.getChannelData(0)
    for (let index = 0; index < channel.length; index++) channel[index] = view.getInt16(index * 2, true) / 32768
    const node = context.createBufferSource()
    node.buffer = buffer; node.connect(context.destination)
    const startAt = Math.max(context.currentTime + 0.025, nextPlayback)
    nextPlayback = startAt + buffer.duration
    playing.add(node)
    const token = session
    node.onended = () => { playing.delete(node); node.disconnect(); if (token === session && !playing.size && active()) state.value = muted.value ? 'muted' : 'listening' }
    node.start(startAt)
    state.value = 'responding'
  }
  function receive(message) {
    if (message.error || message.type === 'error') throw new Error(message.error?.message || message.error || message.detail || message.message || 'The live audio service is unavailable.')
    if (message.type === 'status' && ['unavailable', 'error', 'failed'].includes(message.state)) throw new Error(message.message || message.detail || 'The live audio service is unavailable.')
    if (message.setupComplete || message.setup_complete) {
      ready = true; clearTimeout(setupTimer)
      state.value = muted.value ? 'muted' : 'listening'
    }
    const content = message.serverContent || message.server_content
    if (!content) return
    if (content.interrupted) clearPlayback()
    addTranscript('you', (content.inputTranscription || content.input_transcription)?.text)
    addTranscript('assistant', (content.outputTranscription || content.output_transcription)?.text)
    for (const part of (content.modelTurn || content.model_turn)?.parts || []) {
      const inline = part.inlineData || part.inline_data
      if (inline?.data) playback(inline.data, inline.mimeType || inline.mime_type)
    }
    if (content.turnComplete || content.turn_complete) { turn++; if (!playing.size) state.value = muted.value ? 'muted' : 'listening' }
  }
  async function start() {
    if (active()) return
    if (!navigator.mediaDevices?.getUserMedia || !(window.AudioContext || window.webkitAudioContext) || !window.AudioWorkletNode) { fail('This browser does not support the required microphone and AudioWorklet APIs.'); return }
    error.value = ''; state.value = 'connecting'; seconds.value = 0; transcript.value = []; turn = 0
    const token = ++session
    const started = Date.now()
    limitTimer = setTimeout(() => { if (token === session) stop('ended') }, 60000)
    clockTimer = setInterval(() => { seconds.value = Math.min(60, Math.floor((Date.now() - started) / 1000)) }, 1000)
    try {
      context = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' })
      if (context.sampleRate < 16000) throw new Error('This audio device cannot provide the required 16 kHz microphone stream.')
      await context.resume()
      const acquired = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true }, video: false })
      if (token !== session) { acquired.getTracks().forEach(track => track.stop()); return }
      stream = acquired
      await context.audioWorklet.addModule('/pcm-worklet.js')
      if (token !== session) return
      source = context.createMediaStreamSource(stream)
      worklet = new AudioWorkletNode(context, 'workstation-pcm')
      worklet.onprocessorerror = () => { if (token === session) fail('The microphone processor stopped. The session has ended; start a new session to try again.') }
      silentGain = context.createGain(); silentGain.gain.value = 0
      source.connect(worklet); worklet.connect(silentGain); silentGain.connect(context.destination)
      const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:'
      socket = new WebSocket(`${protocol}//${location.host}/ws/ai/audio`)
      worklet.port.onmessage = event => {
        level.value = muted.value ? 0 : event.data.level || 0
        if (token !== session || !ready || muted.value || socket?.readyState !== WebSocket.OPEN) return
        if (socket.bufferedAmount > 128000) { fail('The audio connection fell behind. The session has stopped.'); return }
        const bytes = new Uint8Array(event.data.pcm)
        const data = btoa(String.fromCharCode(...bytes))
        socket.send(JSON.stringify({ audio: { data, mime_type: 'audio/pcm;rate=16000' } }))
      }
      setupTimer = setTimeout(() => { if (token === session) fail('The live audio provider did not finish connecting. Try again when the service is available.') }, 20000)
      socket.onmessage = event => { if (token !== session) return; try { receive(JSON.parse(event.data)) } catch (problem) { fail(problem.message) } }
      socket.onerror = () => { if (token === session) fail('The live audio socket could not connect.') }
      socket.onclose = () => { if (token === session) { error.value = 'The live audio connection closed.'; stop('ended') } }
    } catch (problem) {
      if (token !== session) return
      fail(problem.name === 'NotAllowedError' ? 'Microphone permission was denied. Allow microphone access in your browser, then start a new session.' : problem.name === 'NotFoundError' ? 'No microphone was found.' : problem.message || 'The audio session could not start.')
    }
  }
  function toggleMute() {
    if (!active()) return
    muted.value = !muted.value
    stream?.getAudioTracks().forEach(track => { track.enabled = !muted.value })
    worklet?.port.postMessage({ type: 'mute', value: muted.value })
    level.value = 0
    if (!playing.size) state.value = muted.value ? 'muted' : 'listening'
  }
  onBeforeUnmount(() => stop('ended'))
  return { state, error, muted, level, seconds, transcript, start, stop, toggleMute }
}
