import { test, expect } from '@playwright/test'
import { createHash } from 'node:crypto'
import { mkdir } from 'node:fs/promises'
import { dirname } from 'node:path'
import { fileURLToPath } from 'node:url'

// The disposable 8123 server always injects BrowserProvider. These tests never
// read a Gemini key, contact a model, or request a human microphone.
const BACKEND = 'http://127.0.0.1:8123'
async function status(request) { return (await request.get(`${BACKEND}/api/ai/status`)).json() }
async function providerRequests(request) { return (await request.get(`${BACKEND}/_test/provider-requests`)).json() }
function money(value) { return Number(value).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) }

test('TEST MOCK: checked recorded decision reaches a later fill; grounded chat and actual chart PNG persist without changing the SMA account', async ({ page, request }) => {
  test.setTimeout(45000)
  const pageErrors = [], consoleErrors = [], failedResponses = []
  page.on('pageerror', error => pageErrors.push(error.message))
  page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()) })
  page.on('response', response => { if (response.status() >= 400) failedResponses.push({ url: response.url(), status: response.status() }) })
  const paperBefore = (await (await request.get(`${BACKEND}/api/strategy`)).json()).paper

  await page.goto('/', { waitUntil: 'domcontentloaded' })
  await page.getByTestId('assistant-workspace-toggle').focus()
  await page.keyboard.press('Enter')
  const assistant = page.getByTestId('ai-workspace')
  await expect(assistant).toBeVisible()
  await expect(page.getByTestId('ai-mock-provider')).toHaveText('TEST MOCK provider · no live model requests')
  await page.getByTestId('ai-session-mode').click()
  await page.getByTestId('ai-bot-mode').selectOption('recorded')
  await expect(page.getByTestId('ai-bot-toggle')).toHaveText('Start bot')
  await page.getByTestId('ai-bot-toggle').click()
  await expect.poll(async () => (await status(request)).account.fills.length, { timeout: 15000, intervals: [75, 125, 200] }).toBeGreaterThan(0)
  // Stop through the actual UI immediately after a later execution exists. This
  // bounds this test to at most the bot's three calls plus chat/vision/failure.
  await page.getByTestId('ai-bot-toggle').click()
  await expect(page.getByTestId('ai-bot-toggle')).toHaveText('Start bot')
  const paused = await status(request)
  expect(paused.provider.mode).toBe('mock')
  expect(paused.bot).toMatchObject({ enabled: false, mode: 'recorded', state: 'paused' })
  const filled = paused.decisions.find(decision => decision.fill_id && decision.validation.status === 'APPROVED')
  expect(filled).toBeTruthy()
  expect(filled).toMatchObject({ provider_called: true, provider_mode: 'mock', proposed: { action: 'BUY', signal_alignment: 'ALIGNED' }, final_action: 'BUY' })
  const fill = paused.account.fills.find(item => item.id === filled.fill_id)
  const order = paused.account.orders.find(item => item.id === filled.order_id)
  const signal = paused.account.signals.find(item => item.id === filled.signal_id)
  expect(order).toMatchObject({ signal_id: signal.id, status: 'filled', fill_id: fill.id, side: 'BUY', quantity: 10 })
  expect(fill).toMatchObject({ signal_id: signal.id, order_id: order.id, side: 'BUY', price: '59.875', quantity: 10, fee: '1', cash_after: '9400.25', quantity_after: 10 })
  expect(fill.execution_ms).toBe((signal.time + 60) * 1000)
  expect(fill.execution_ms).toBeGreaterThan(signal.time * 1000)
  expect(fill.event_id).not.toBe(order.confirmation_event_id)
  expect(filled.account_before).toMatchObject({ cash: '10000', quantity: 0 })
  expect(filled.account_after).toMatchObject({ cash: fill.cash_after, quantity: fill.quantity_after })
  await expect(page.getByTestId('ai-cash')).toHaveText(money(paused.account.account.cash))
  await expect(page.getByTestId('ai-quantity')).toHaveText(String(paused.account.account.quantity))
  await page.getByTestId('ai-decision-select').selectOption(filled.id)
  await expect(page.getByTestId('ai-decision-trace')).toContainText('APPROVED')
  await assistant.getByText('Decision & execution records', { exact: true }).click()
  await expect(assistant.locator('.ai-decisions').getByText(filled.id, { exact: true })).toBeVisible()
  await expect(assistant.locator('.ai-decisions').getByText(fill.id, { exact: true })).toBeVisible()
  await assistant.getByText('Decision & execution records', { exact: true }).click()

  await page.getByTestId('ai-tab-conversation').click()
  await page.getByTestId('ai-chat-input').fill('Explain my current cash, quantity and latest decision using this recorded session.')
  const chatResponsePromise = page.waitForResponse(response => response.url().endsWith('/api/ai/chat') && response.request().method() === 'POST')
  await page.getByTestId('ai-chat-send').click()
  const chatResponse = await chatResponsePromise
  expect(chatResponse.status()).toBe(200)
  expect(chatResponse.request().postDataJSON()).toEqual({ message: 'Explain my current cash, quantity and latest decision using this recorded session.', view_mode: 'recorded' })
  const chatState = await chatResponse.json()
  await expect(page.getByTestId('ai-chat-log')).toContainText(`cash ${paused.account.account.cash}, quantity ${paused.account.account.quantity}`)
  const requestsAfterChat = (await providerRequests(request)).requests
  const chatRequest = requestsAfterChat.findLast(item => item.purpose === 'chat')
  expect(chatRequest.context).toMatchObject({ mode: 'recorded', symbol: 'BHP.AX', source: 'Yahoo Finance', account: { cash: paused.account.account.cash, quantity: paused.account.account.quantity }, indicators: { fast_period: 5, slow_period: 20, forming_excluded: true } })
  expect(chatRequest.context.recent_completed_candles.length).toBeGreaterThanOrEqual(20)
  expect(chatState.chat.at(-1).context_id).toBe(chatRequest.context.context_id)

  await page.getByTestId('ai-tab-chart').click()
  await page.getByTestId('ai-capture-chart').click()
  await expect(page.getByTestId('ai-chart-preview')).toBeVisible()
  const visionResponsePromise = page.waitForResponse(response => response.url().endsWith('/api/ai/vision') && response.request().method() === 'POST')
  await page.getByTestId('ai-analyze-chart').click()
  const visionResponse = await visionResponsePromise
  expect(visionResponse.status()).toBe(200)
  const payload = visionResponse.request().postDataJSON()
  expect(Object.keys(payload).sort()).toEqual(['captured_ms', 'image', 'view_mode'])
  expect(payload.view_mode).toBe('recorded')
  const png = Buffer.from(payload.image.replace('data:image/png;base64,', ''), 'base64')
  expect(png.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]))).toBeTruthy()
  expect(png.length).toBeGreaterThan(10000)
  expect(png.readUInt32BE(16)).toBeGreaterThan(600)
  expect(png.readUInt32BE(20)).toBeGreaterThan(200)
  expect(await page.getByTestId('ai-chart-preview').getAttribute('src')).toBe(payload.image)
  const imageHash = createHash('sha256').update(png).digest('hex')
  const visionState = await visionResponse.json()
  expect(visionState.vision).toMatchObject({ image_sha256: imageHash, bytes: png.length, captured_ms: payload.captured_ms, mode: 'recorded', symbol: 'BHP.AX' })
  const visionRequest = (await providerRequests(request)).requests.findLast(item => item.purpose === 'vision')
  expect(visionRequest).toMatchObject({ image_sha256: imageHash, image_bytes: png.length, context: { mode: 'recorded', symbol: 'BHP.AX' } })
  const storedImage = await request.get(`${BACKEND}${visionState.vision.image_url}`)
  expect(storedImage.status()).toBe(200)
  expect(storedImage.headers()['content-type']).toContain('image/png')
  expect((await storedImage.body()).equals(png)).toBeTruthy()
  await expect(page.getByTestId('ai-vision-result')).toContainText('actual PNG chart bytes arrived')

  // Refresh retrieves the durable AI run, linked execution, chat and image record.
  await page.reload({ waitUntil: 'domcontentloaded' })
  await page.getByTestId('ai-session-mode').click()
  await expect(page.getByTestId('ai-cash')).toHaveText(money(paused.account.account.cash))
  const reloaded = await status(request)
  expect(reloaded.bot.run_id).toBe(paused.bot.run_id)
  expect(reloaded.account.fills).toEqual(paused.account.fills)
  await expect(page.getByTestId('ai-chat-log')).toContainText('TEST MOCK grounded response')
  await page.getByTestId('ai-tab-chart').click()
  await expect(page.getByTestId('ai-vision-result')).toContainText('This fixture is not live vision interpretation')
  await assistant.getByText('Image & model record', { exact: true }).click()
  const retrievedImage = page.getByTestId('ai-vision-result').getByAltText('Chart image sent for the saved analysis')
  await expect.poll(() => retrievedImage.evaluate(image => image.complete && image.naturalWidth > 600)).toBeTruthy()
  await assistant.getByText('Image & model record', { exact: true }).click()

  for (const viewport of [{ width: 1280, height: 800 }, { width: 1100, height: 800 }, { width: 1440, height: 900 }]) {
    await page.setViewportSize(viewport)
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy()
    const target = await page.getByTestId('ai-tab-conversation').boundingBox()
    expect(target.width).toBeGreaterThanOrEqual(24)
    expect(target.height).toBeGreaterThanOrEqual(24)
  }
  await page.getByTestId('ai-mock-provider').scrollIntoViewIfNeeded()
  const screenshot = fileURLToPath(new URL('../../submissions/4.3/evidence/mock-assistant-screen.png', import.meta.url))
  await mkdir(dirname(screenshot), { recursive: true })
  await page.screenshot({ path: screenshot, fullPage: true })

  await page.getByTestId('ai-tab-conversation').focus()
  await page.keyboard.press('Enter')
  await page.getByTestId('ai-chat-input').focus()
  await expect(page.getByTestId('ai-chat-input')).toBeFocused()
  expect(await page.getByTestId('ai-chat-input').evaluate(element => getComputedStyle(element).outlineWidth)).toBe('2px')
  await page.getByTestId('ai-chat-input').fill('test provider failure')
  const failedChatPromise = page.waitForResponse(response => response.url().endsWith('/api/ai/chat') && response.status() === 503)
  await page.getByTestId('ai-chat-send').click()
  await failedChatPromise
  await expect(page.getByTestId('ai-request-error')).toContainText('unavailable')
  const afterFailure = await status(request)
  expect(afterFailure.account).toEqual(reloaded.account)
  expect(afterFailure.chat).toEqual(reloaded.chat)
  expect((await (await request.get(`${BACKEND}/api/strategy`)).json()).paper).toEqual(paperBefore)
  const allRequests = (await providerRequests(request)).requests
  expect(allRequests.length).toBeLessThanOrEqual(6)
  expect(allRequests.filter(item => item.purpose === 'vision')).toHaveLength(1)
  expect(allRequests.filter(item => item.purpose === 'chat')).toHaveLength(2)
  expect(pageErrors).toEqual([])
  expect(failedResponses).toEqual([{ url: 'http://127.0.0.1:5174/api/ai/chat', status: 503 }])
  expect(consoleErrors.filter(message => !/Failed to load resource: the server responded with a status of 503/.test(message))).toEqual([])
})

test('TEST MOCK: denied microphone and unavailable audio provider release real browser resources from a synthetic input', async ({ page, request }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const before = (await status(request)).account
  await page.addInitScript(() => {
    const NativeAudioContext = window.AudioContext
    const audit = window.__voiceAudit = { mode: 'deny', requests: 0, opened: 0, closed: 0, tracks: 0, stopped: 0, generatorClosed: 0 }
    window.AudioContext = class extends NativeAudioContext {
      constructor(...args) { super(...args); audit.opened++ }
      close() { audit.closed++; return super.close() }
    }
    navigator.mediaDevices.getUserMedia = async constraints => {
      audit.requests++
      if (constraints.video !== false) throw new Error('The app unexpectedly requested a camera.')
      if (audit.mode === 'deny') throw new DOMException('TEST MOCK microphone permission denial', 'NotAllowedError')
      // An oscillator feeds a MediaStreamDestination only, never the speakers.
      // No physical microphone or live voice provider is involved.
      const generator = new NativeAudioContext()
      await generator.resume()
      const oscillator = generator.createOscillator()
      const destination = generator.createMediaStreamDestination()
      oscillator.connect(destination); oscillator.start()
      const track = destination.stream.getAudioTracks()[0]
      const stop = track.stop.bind(track)
      audit.tracks++
      Object.defineProperty(track, 'stop', { value: () => {
        audit.stopped++; stop(); oscillator.stop(); oscillator.disconnect()
        generator.close().then(() => { audit.generatorClosed++ })
      } })
      return destination.stream
    }
  })
  await page.goto('/', { waitUntil: 'domcontentloaded' })
  await page.getByTestId('assistant-workspace-toggle').click()
  await expect(page.getByTestId('ai-mock-provider')).toBeVisible()
  await page.getByTestId('ai-tab-voice').click()
  await page.getByTestId('ai-voice-start').click()
  await expect(page.getByTestId('ai-voice-error')).toContainText('permission was denied')
  await expect.poll(() => page.evaluate(() => ({ requests: __voiceAudit.requests, opened: __voiceAudit.opened, closed: __voiceAudit.closed, tracks: __voiceAudit.tracks }))).toEqual({ requests: 1, opened: 1, closed: 1, tracks: 0 })
  await page.evaluate(() => { __voiceAudit.mode = 'synthetic' })
  await page.getByTestId('ai-voice-start').click()
  await expect(page.getByTestId('ai-voice-error')).toContainText('provider is unavailable')
  await expect.poll(() => page.evaluate(() => ({ requests: __voiceAudit.requests, opened: __voiceAudit.opened, closed: __voiceAudit.closed, tracks: __voiceAudit.tracks, stopped: __voiceAudit.stopped, generatorClosed: __voiceAudit.generatorClosed }))).toEqual({ requests: 2, opened: 2, closed: 2, tracks: 1, stopped: 1, generatorClosed: 1 })
  await expect(page.getByTestId('ai-voice-stop')).toBeDisabled()
  await expect(page.getByTestId('ai-voice-mute')).toBeDisabled()
  await expect(page.getByTestId('ai-voice-start')).toBeEnabled()
  expect(await page.getByLabel('Actual microphone audio level').evaluate(meter => meter.value)).toBe(0)
  expect((await status(request)).account).toEqual(before)
  expect(errors).toEqual([])
})

test('TEST MOCK: a delayed old-view response cannot replace a new draft; 125% CSS content zoom preserves keyboard controls at 1280×800', async ({ page, request }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  const requestsBefore = (await providerRequests(request)).requests.length
  const snapshot = await status(request)
  const staleText = 'TEST MOCK stale answer from the previous live view'
  const stale = structuredClone(snapshot)
  stale.chat = [{ role: 'assistant', content: staleText, context_id: 'mock-old-context', created_ms: 1000 }]
  // Simulate a response already queued by the browser, which AbortController
  // alone cannot reliably invalidate. No request reaches the model/backend.
  await page.addInitScript(() => {
    const nativeFetch = window.fetch.bind(window)
    window.fetch = (input, init) => String(input).endsWith('/api/ai/chat')
      ? nativeFetch(input, { ...init, signal: undefined }) : nativeFetch(input, init)
  })
  let arrived = false, release
  const gate = new Promise(resolve => { release = resolve })
  await page.route('**/api/ai/chat', async route => {
    expect(route.request().postDataJSON()).toMatchObject({ view_mode: 'live' })
    arrived = true
    await gate
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(stale) })
  })
  await page.goto('/', { waitUntil: 'domcontentloaded' })
  await page.getByTestId('assistant-workspace-toggle').click()
  await expect(page.getByTestId('ai-mock-provider')).toBeVisible()
  await page.getByTestId('ai-chat-input').fill('TEST MOCK old live-view question')
  await page.getByTestId('ai-chat-send').click()
  await expect.poll(() => arrived).toBeTruthy()
  await page.getByTestId('historical-mode').click()
  await expect(page.getByTestId('ai-chat-input')).toBeEnabled()
  const newDraft = 'Keep this new historical-view draft'
  await page.getByTestId('ai-chat-input').fill(newDraft)
  const oldResponse = page.waitForResponse(response => response.url().endsWith('/api/ai/chat') && response.request().method() === 'POST')
  release()
  await (await oldResponse).finished()
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
  await expect(page.getByTestId('ai-chat-input')).toHaveValue(newDraft)
  await expect(page.getByTestId('ai-chat-log')).not.toContainText(staleText)
  await expect(page.getByTestId('ai-request-error')).toHaveCount(0)

  // A later status poll can legitimately retrieve a previously saved image.
  // It must stay labeled as previous, with its own mode/time/run provenance.
  const previous = structuredClone(snapshot)
  previous.vision = { id: 'mock-old-analysis', text: 'TEST MOCK saved interpretation from another view.',
    mode: 'recorded', symbol: 'TEST', run_id: 'mock-old-recorded-run', captured_ms: 1000,
    provider: 'TEST MOCK', model: 'mock-vision', image_sha256: 'mock-hash' }
  await page.route('**/api/ai/status', route => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(previous) }))
  await page.getByTestId('ai-tab-chart').click()
  await expect(page.getByTestId('ai-vision-result')).toContainText('TEST MOCK saved interpretation from another view.')
  await expect(page.getByTestId('ai-vision-result').getByRole('heading')).toHaveText('Previous chart interpretation')
  await expect(page.getByTestId('ai-vision-result')).toContainText('TEST · recorded')
  await expect(page.getByTestId('ai-vision-result')).toContainText('mock-old-recorded-run')

  // This explicitly simulates content enlargement. It is not a claim that the
  // browser's native zoom shortcut or a physical screen reader was exercised.
  await page.setViewportSize({ width: 1280, height: 800 })
  await page.evaluate(() => { document.documentElement.style.zoom = '1.25' })
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1)).toBeTruthy()
  await page.getByTestId('ai-tab-conversation').focus()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  await expect(page.getByTestId('ai-tab-chart')).toBeFocused()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Tab')
  await expect(page.getByTestId('ai-capture-chart')).toBeFocused()
  const focus = await page.getByTestId('ai-capture-chart').evaluate(element => ({
    width: Number.parseFloat(getComputedStyle(element).outlineWidth),
    zoom: Number.parseFloat(getComputedStyle(document.documentElement).zoom),
    style: getComputedStyle(element).outlineStyle,
  }))
  expect(focus.style).toBe('solid')
  // Chromium quantizes computed CSS widths under zoom (1.6 × 1.25 = 2
  // displayed pixels), so inspect the displayed indicator rather than 2px text.
  expect(focus.width * focus.zoom).toBeGreaterThanOrEqual(1.99)
  const bounds = await page.getByTestId('ai-capture-chart').boundingBox()
  expect(bounds.width).toBeGreaterThanOrEqual(24)
  expect(bounds.height).toBeGreaterThanOrEqual(24)
  expect(bounds.x).toBeGreaterThanOrEqual(0)
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(1281)
  expect((await providerRequests(request)).requests.length).toBe(requestsBefore)
  expect(errors).toEqual([])
})
