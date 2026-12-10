<script setup>
import { computed, nextTick, onBeforeUnmount, ref, shallowRef, watch } from 'vue'
import { useVoice } from './useVoice'

const props = defineProps({ state: Object, error: String, active: Boolean, viewMode: String, runId: [String, Number], blocked: Boolean, captureChart: Function })
const emit = defineEmits(['update', 'refresh', 'session'])
const tab = ref('conversation')
const draft = ref('')
const busy = ref('')
const problem = ref('')
const botMode = ref('recorded')
const captured = shallowRef(null)
const selectedDecision = ref(null)
const chatLog = ref(null)
const voice = useVoice()
const provider = computed(() => props.state?.provider || {})
const bot = computed(() => props.state?.bot || {})
const simulation = computed(() => props.state?.account || {})
const account = computed(() => simulation.value.account || {})
const messages = computed(() => (props.state?.chat || []).filter(message => ['user', 'assistant'].includes(message.role)).slice(-40))
const decisions = computed(() => (props.state?.decisions || []).slice().sort((a, b) => b.created_ms - a.created_ms).slice(0, 40))
const decision = computed(() => decisions.value.find(item => item.id === selectedDecision.value) || decisions.value[0])
const vision = computed(() => props.state?.vision)
const voiceActive = computed(() => ['connecting', 'listening', 'responding', 'muted'].includes(voice.state.value))
const contextLabel = computed(() => props.blocked ? 'Recorded market replay' : props.viewMode === 'historical' ? 'Historical chart' : props.viewMode === 'recorded' ? 'Recorded AI session' : 'Live market view')
const controlsDisabled = computed(() => !provider.value.available || props.blocked || Boolean(busy.value))
const selectedRun = computed(() => props.viewMode === 'historical' ? props.runId ?? null : props.state?.bot?.mode === props.viewMode ? props.state?.bot?.run_id ?? null : null)
const currentVision = computed(() => Boolean(captured.value && vision.value && vision.value.mode === props.viewMode
  && captured.value.view_mode === props.viewMode && captured.value.captured_ms === vision.value.captured_ms
  && captured.value.symbol === vision.value.symbol && (!selectedRun.value || selectedRun.value === vision.value.run_id)))
let controller, requestGeneration = 0, operationGeneration = 0

function viewKey() { return JSON.stringify([props.viewMode, props.runId ?? null, selectedRun.value]) }
function invalidateRequests() {
  requestGeneration++; operationGeneration++
  controller?.abort(); controller = null
  busy.value = ''; problem.value = ''
}
function aborted() { return new DOMException('The workstation view changed before the response arrived.', 'AbortError') }

function number(value, precision = 2) { return value == null || !Number.isFinite(Number(value)) ? '—' : Number(value).toLocaleString('en-US', { minimumFractionDigits: precision, maximumFractionDigits: precision }) }
function utc(value, short = false) { if (value == null) return 'Unknown'; const text = new Date(Number(value)).toISOString(); return short ? text.slice(11, 19) : text.slice(0, 19).replace('T', ' ') }
function actionClass(action) { return action === 'BUY' ? 'positive' : action === 'SELL' ? 'negative' : 'neutral' }
function proposalLabel(item) { return item.proposed?.action || (item.provider_called === false ? 'No model call' : item.provider_called === true ? 'No valid response' : 'No model response') }
function rationale(item) { return item.proposed?.rationale || (item.provider_called === false ? 'The backend did not request a model decision.' : 'No valid model rationale was accepted.') }
function captureRange(image) {
  const from = image.visible_from_ms, to = image.visible_to_ms
  if (from == null || to == null || !Number.isFinite(from) || !Number.isFinite(to)) return 'Visible UTC range unavailable'
  const sameDay = new Date(from).toISOString().slice(0, 10) === new Date(to).toISOString().slice(0, 10)
  return `${utc(from, sameDay)}–${utc(to, sameDay)} UTC`
}
function contextBody() { return { view_mode: props.viewMode, ...(props.viewMode === 'historical' && props.runId ? { run_id: props.runId } : {}) } }
async function request(path, body, method = 'POST') {
  controller?.abort()
  const pending = controller = new AbortController()
  const token = ++requestGeneration, view = viewKey()
  const response = await fetch(path, { method, signal: pending.signal, headers: { 'Content-Type': 'application/json' }, ...(body == null ? {} : { body: JSON.stringify(body) }) })
  const result = await response.json()
  // A response may already be queued when fetch is aborted. Check identity as
  // well, so an old view cannot replace new state or clear its current draft.
  if (pending.signal.aborted || token !== requestGeneration || view !== viewKey()) throw aborted()
  if (!response.ok) throw new Error(result.detail?.message || result.detail || result.message || `The request failed (${response.status}).`)
  emit('update', result.ai || result)
  return result
}
async function perform(name, operation) {
  if (busy.value) return
  const token = ++operationGeneration
  busy.value = name; problem.value = ''
  try { await operation() } catch (error) { if (token === operationGeneration && error.name !== 'AbortError') problem.value = error.message }
  finally { if (token === operationGeneration) busy.value = '' }
}
function sendChat() {
  const message = draft.value.trim()
  if (!message || controlsDisabled.value) return
  perform('chat', async () => { await request('/api/ai/chat', { message, ...contextBody() }); if (draft.value.trim() === message) draft.value = ''; await nextTick(); chatLog.value?.scrollTo({ top: chatLog.value.scrollHeight }) })
}
function chatKey(event) { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); sendChat() } }
function toggleBot() { perform('bot', () => request('/api/ai/bot', { enabled: !bot.value.enabled, mode: botMode.value })) }
function evaluate() { perform('decision', () => request('/api/ai/decision', {})) }
async function capture() {
  problem.value = ''
  const view = viewKey(), mode = props.viewMode
  try { const image = await props.captureChart(); if (view === viewKey()) captured.value = { ...image, view_mode: mode } } catch (error) { if (view === viewKey()) problem.value = error.message }
}
function analyze() {
  if (controlsDisabled.value) return
  perform('vision', async () => {
    const view = viewKey(), body = contextBody()
    const image = await props.captureChart()
    if (view !== viewKey()) throw aborted()
    captured.value = { ...image, view_mode: body.view_mode }
    await request('/api/ai/vision', { image: image.image, captured_ms: image.captured_ms, ...body })
  })
}
watch(() => props.state?.bot?.mode, value => { if (value && !bot.value.enabled) botMode.value = value }, { immediate: true })
watch(() => props.active, value => { if (!value) { invalidateRequests(); if (voiceActive.value) voice.stop('ended') } })
watch([() => props.viewMode, () => props.runId, selectedRun], () => { invalidateRequests(); captured.value = null; if (voiceActive.value) voice.stop('ended') })
onBeforeUnmount(invalidateRequests)
</script>

<template>
  <section class="panel ai-workspace" aria-labelledby="assistant-title" data-testid="ai-workspace">
    <header class="panel-heading compact-heading"><h2 id="assistant-title">Assistant</h2><span class="provider-state" :class="provider.available ? 'positive' : 'warning'"><span class="state-dot" aria-hidden="true"></span>{{ provider.available ? provider.provider || 'Gemini' : 'Unavailable' }}</span></header>
    <p v-if="provider.mode === 'mock'" class="ai-provider-notice" role="status" data-testid="ai-mock-provider">TEST MOCK provider · no live model requests</p>
    <p v-if="!provider.available" class="ai-provider-notice" role="status" data-testid="ai-provider-status">{{ provider.message || error || 'The AI provider is not connected. Configure the free-tier provider on the backend to enable model requests.' }}</p>
    <p v-else class="ai-provider-note">{{ provider.provider || 'Gemini' }} <span class="dot-separator">·</span> {{ contextLabel }}</p>

    <section class="ai-simulation" aria-labelledby="ai-account-title">
      <div class="ai-section-title"><h3 id="ai-account-title">AI account</h3><span class="mini-tag simulated-tag">SIMULATED</span></div>
      <div class="ai-account-grid" data-testid="ai-account"><div><span>Equity</span><strong class="mono" data-testid="ai-equity">{{ number(account.equity) }}</strong></div><div><span>Cash</span><strong class="mono" data-testid="ai-cash">{{ number(account.cash) }}</strong></div><div><span>{{ account.quantity_unit === 'BTC' ? 'BTC' : 'Shares' }}</span><strong class="mono" data-testid="ai-quantity">{{ number(account.quantity, 0) }}</strong></div></div>
      <div class="ai-bot-controls"><label><span class="sr-only">AI bot data mode</span><select v-model="botMode" :disabled="bot.enabled || Boolean(busy)" aria-label="AI bot data mode" data-testid="ai-bot-mode"><option value="recorded">Recorded Yahoo session</option><option value="live">Live Yahoo observations</option></select></label><button :class="bot.enabled ? 'secondary-button' : 'primary-button'" :disabled="Boolean(busy) || (!bot.enabled && (!provider.available || blocked))" @click="toggleBot" data-testid="ai-bot-toggle">{{ busy === 'bot' ? 'Applying…' : bot.enabled ? 'Stop bot' : 'Start bot' }}</button></div>
      <div class="ai-bot-state" role="status"><span :class="bot.enabled ? 'positive' : 'neutral'">{{ bot.enabled ? 'Bot on' : 'Bot off' }}</span><span>{{ bot.state || 'Not started' }}</span><span v-if="bot.mode === 'recorded'" class="mono">{{ bot.position || 0 }} / {{ bot.total || 0 }} bars</span></div>
      <p class="ai-small-copy">A separate account from the SMA paper ledger. Up to three model checks per start; every action passes backend checks.</p>
      <div class="ai-secondary-actions"><button class="quiet-button" :disabled="controlsDisabled" @click="evaluate" data-testid="ai-evaluate">{{ busy === 'decision' ? 'Evaluating…' : 'Evaluate AI session' }}</button><button class="quiet-button" @click="emit('session')" data-testid="ai-open-session">View AI session</button></div>
      <p v-if="bot.error" class="ai-error">{{ bot.error }}</p>
    </section>

    <nav class="ai-tabs" aria-label="Assistant workspace"><button v-for="item in ['conversation', 'chart', 'voice']" :key="item" :aria-pressed="tab === item" :class="{ active: tab === item }" @click="tab = item" :data-testid="`ai-tab-${item}`">{{ item[0].toUpperCase() + item.slice(1) }}</button></nav>
    <p v-if="blocked" class="ai-provider-notice">The 4.1 replay has its own clock. Open an AI session to discuss or evaluate recorded data.</p>
    <div v-if="tab === 'conversation'" class="ai-conversation">
      <div ref="chatLog" class="ai-chat-log" aria-label="Assistant conversation" data-testid="ai-chat-log">
        <div v-if="!messages.length" class="ai-empty"><strong>Ask about what you see.</strong><p>The assistant can explain a crossover, account change or checked decision using the workstation’s saved context.</p><p>Conversation cannot place orders.</p></div>
        <article v-for="(message, index) in messages" :key="`${message.created_ms}-${index}`" class="ai-chat-message"><header><strong>{{ message.role === 'user' ? 'You' : 'Assistant' }}</strong><time>{{ utc(message.created_ms, true) }} UTC</time></header><p>{{ message.content }}</p><details v-if="message.context_id" class="quiet-details"><summary>Context reference</summary><span class="mono ai-record-id">{{ message.context_id }}</span></details></article>
      </div>
      <form class="ai-chat-form" @submit.prevent="sendChat"><label for="assistant-message">{{ contextLabel }}</label><textarea id="assistant-message" v-model="draft" rows="3" maxlength="2000" placeholder="Ask about this candle, signal or account…" :disabled="!provider.available || blocked || busy === 'chat'" @keydown="chatKey" data-testid="ai-chat-input"></textarea><div><button class="quiet-button" type="button" :disabled="!messages.length || Boolean(busy)" @click="perform('clear', () => request('/api/ai/chat', null, 'DELETE'))">Clear conversation</button><button class="primary-button" type="submit" :disabled="controlsDisabled || !draft.trim()" data-testid="ai-chat-send">{{ busy === 'chat' ? 'Thinking…' : 'Send' }}</button></div></form>
    </div>
    <div v-else-if="tab === 'chart'" class="ai-chart-analysis">
      <p class="ai-body-copy">Send the chart you’re looking at, including its candles, moving averages, volume and markers.</p>
      <div class="ai-secondary-actions"><button class="secondary-button" :disabled="blocked || Boolean(busy)" @click="capture" data-testid="ai-capture-chart">Capture chart</button><button class="primary-button" :disabled="controlsDisabled" @click="analyze" data-testid="ai-analyze-chart">{{ busy === 'vision' ? 'Analyzing…' : 'Analyze chart' }}</button></div>
      <figure v-if="captured" class="ai-chart-capture"><img :src="captured.image" alt="Actual captured chart viewport, including candles, SMA lines and volume" data-testid="ai-chart-preview" /><figcaption>{{ utc(captured.captured_ms, true) }} UTC · {{ captured.candle_count }} visible candles <span v-if="captured.visible_from_ms != null">· {{ captureRange(captured) }}</span></figcaption></figure>
      <article v-if="vision?.text" class="ai-vision-result" data-testid="ai-vision-result"><h3>{{ currentVision ? 'Chart interpretation' : 'Previous chart interpretation' }}</h3><p>{{ vision.text }}</p><p class="ai-small-copy">{{ vision.symbol }} · {{ vision.mode }} · {{ utc(vision.captured_ms) }} UTC</p><p class="ai-small-copy ai-record-id mono">Run {{ vision.run_id || 'Unknown' }}</p><details class="quiet-details"><summary>Image &amp; model record</summary><img v-if="vision.image_url" :src="vision.image_url" alt="Chart image sent for the saved analysis" /><p class="ai-record-id mono">{{ vision.image_sha256 }}</p><p>{{ vision.provider }} · {{ vision.model }}</p></details></article>
      <p v-if="vision?.error" class="ai-error">{{ vision.error }}</p><p class="ai-small-copy">Visual interpretation is separate from measured values. Backend prices and execution rules remain authoritative.</p>
    </div>
    <div v-else class="ai-voice">
      <p class="ai-body-copy">Talk through the AI session’s market context and decisions. Audio goes through Gemini Live; it does not place orders.</p>
      <div class="voice-status" role="status"><span class="state-dot" :class="voiceActive ? 'positive' : 'neutral'" aria-hidden="true"></span><strong>{{ voice.state.value === 'idle' ? 'Ready when you are' : voice.state.value }}</strong><span class="mono">{{ voice.seconds.value }} / 60s</span></div>
      <meter min="0" max="1" :value="voice.level.value" aria-label="Actual microphone audio level" class="voice-level"></meter>
      <div class="ai-secondary-actions"><button class="primary-button" :disabled="!provider.available || blocked || voiceActive" @click="voice.start" data-testid="ai-voice-start">Start voice session</button><button class="secondary-button" :disabled="!voiceActive" @click="voice.stop('ended')" data-testid="ai-voice-stop">Stop</button><button class="quiet-button" :disabled="!voiceActive" :aria-pressed="voice.muted.value" @click="voice.toggleMute" data-testid="ai-voice-mute">{{ voice.muted.value ? 'Unmute' : 'Mute' }}</button></div>
      <p v-if="voice.error.value" class="ai-error" role="alert" data-testid="ai-voice-error">{{ voice.error.value }}</p>
      <div class="voice-transcript" aria-label="Live voice transcript"><article v-for="entry in voice.transcript.value" :key="entry.id"><strong>{{ entry.role === 'you' ? 'You' : 'Assistant' }}</strong><p>{{ entry.text }}</p></article><p v-if="!voice.transcript.value.length" class="ai-small-copy">The transcript appears after the provider returns recognized speech. Sessions stop after 60 seconds and release the microphone.</p></div>
    </div>
    <p v-if="problem || error" class="ai-error" role="alert" data-testid="ai-request-error">{{ problem || error }}</p>

    <section class="ai-decisions" aria-labelledby="ai-decisions-title"><div class="ai-section-title"><h3 id="ai-decisions-title">Decision history</h3><span class="mono">{{ decisions.length }}</span></div><p v-if="!decision" class="ai-small-copy">No model decisions yet. The account changes only after a checked decision creates an order and a later fill.</p><template v-else><label class="sr-only" for="ai-decision-select">Inspect AI decision</label><select id="ai-decision-select" v-model="selectedDecision" data-testid="ai-decision-select"><option :value="null">Latest decision</option><option v-for="item in decisions" :key="item.id" :value="item.id">{{ utc(item.created_ms, true) }} · {{ item.mode }} · {{ item.run_id }} · {{ proposalLabel(item) }} → {{ item.final_action }}</option></select><div class="ai-decision-summary"><strong :class="actionClass(decision.final_action)">{{ proposalLabel(decision) }} <span aria-hidden="true">→</span> {{ decision.final_action }}</strong><span>{{ decision.validation?.status }}</span></div><p class="ai-small-copy ai-record-id">Saved {{ decision.mode }} decision · <span class="mono">{{ decision.run_id }}</span></p><p class="ai-body-copy">{{ rationale(decision) }}</p><p class="ai-small-copy">{{ decision.validation?.reason }}</p><div class="ai-decision-path" data-testid="ai-decision-trace"><span>Model proposal <strong>{{ proposalLabel(decision) }}</strong></span><span>Backend check <strong>{{ decision.validation?.status }}</strong></span><span>Final action <strong>{{ decision.final_action }}</strong></span><span>Decision account equity <strong class="mono">{{ number(decision.account_after?.equity ?? decision.account_after?.account?.equity) }}</strong></span></div><details class="quiet-details"><summary>Decision &amp; execution records</summary><dl class="ai-record-list"><div v-for="(value, name) in { Decision: decision.id, Run: decision.run_id, Signal: decision.signal_id, Context: decision.context_id, Order: decision.order_id, Fill: decision.fill_id, Provider: decision.provider, Model: decision.model, Mode: decision.mode }" :key="name"><dt>{{ name }}</dt><dd class="mono">{{ value ?? 'None' }}</dd></div><div><dt>Created / UTC</dt><dd class="mono">{{ utc(decision.created_ms) }}</dd></div><div><dt>Self-reported confidence</dt><dd>{{ decision.proposed?.confidence ?? 'Unknown' }} · not a calibrated success probability</dd></div><div><dt>Risk flags</dt><dd>{{ decision.proposed?.risk_flags?.join(', ') || 'None reported' }}</dd></div></dl></details></template></section>
    <details class="quiet-details ai-provider-record"><summary>Provider &amp; context</summary><dl class="ai-record-list"><div v-for="(value, name) in { Provider: provider.provider, Text: provider.text_model, Voice: provider.live_model, Context: state?.context?.context_id, Mode: state?.context?.mode, Source: state?.context?.source, Feed: state?.context?.feed_status }" :key="name"><dt>{{ name }}</dt><dd>{{ value ?? 'Unavailable' }}</dd></div><div><dt>Source / UTC</dt><dd class="mono">{{ utc(state?.context?.source_ms) }}</dd></div><div><dt>Receipt / UTC</dt><dd class="mono">{{ utc(state?.context?.received_ms) }}</dd></div></dl></details>
  </section>
</template>
