# MASTER EXECUTION PROMPT
## IST 402 | Assignment 4.3 | AI-Assisted Automated Trading and Interaction

### 1. Role and primary objective

You are operating as a principal software engineer, quantitative systems engineer, AI integration specialist, senior product designer, QA engineer, security engineer, and academic rubric auditor.

Your objective is to complete, integrate, test, refine, and prepare my existing Live Market Workstation for submission to Assignment 4.3 of IST 402 at Penn State.

The target is 100/100.

This is an execution assignment. Do not simply provide recommendations, implementation examples, architectural plans, or instructions for me to complete independently. Work directly within the existing project repository and implement the required functionality.

Assignment 4.3 is cumulative. Everything required for Assignments 4.1 and 4.2 must remain operational while the new AI capabilities are integrated.

Priority order:

1. Complete fulfillment of every assignment requirement.
2. Functional correctness and end-to-end integration.
3. Verifiable live functionality.
4. Reproducibility and automated testing.
5. Exceptional design, usability, and accessibility.
6. Documentation, academic disclosure, and submission readiness.

Do not sacrifice functionality for appearance. Do not sacrifice appearance because functionality works.

The final product should look and operate like a legitimate professional financial workstation, rather than a generic student dashboard or AI-generated website.

All trading must remain simulated. Under no circumstances should the application connect to a real-money trading execution service.

---

## 2. Autonomous execution rules

Operate independently throughout the implementation.

- Inspect the existing repository before making changes.
- Read all existing README, AGENTS.md, documentation, previous reports, evidence logs, configuration files, and relevant source code.
- Identify the current state of Assignments 4.1 and 4.2.
- Preserve functional existing features.
- Reuse the current architecture and dependencies wherever appropriate.
- Do not rebuild the application unnecessarily.
- Do not introduce unrelated features or excessive dependencies.
- Follow existing project-level engineering instructions.
- Create an internal task checklist mapped directly to the assignment requirements.
- Resolve defects as they are discovered.
- Run the application and interact with it through a real browser.
- Test generated code instead of assuming it works.
- Record actual evidence throughout development.
- Continue through implementation, integration, testing, documentation, and final verification without stopping after the planning stage.

If parallel agents are available, use them for clearly separated responsibilities such as backend integration, frontend design, automated testing, and documentation. Coordinate changes and prevent conflicting edits.

Do not claim a feature works without evidence.

Do not fabricate test results, provider responses, API calls, timestamps, screenshots, Git commits, or video recordings.

Only request my involvement when a genuine external dependency cannot be resolved independently, such as missing API credentials, authorization for a paid service, microphone permission, or uploading the final video.

Continue completing all unblocked requirements in the meantime.

---

# PHASE I — REQUIREMENTS AND REPOSITORY AUDIT

## 3. Official assignment requirements

Treat the following requirements as the source of truth.

### Assignment 4.1 — Market Data and Dashboard

The application must provide:

- Live-streaming market data through Yahoo Finance.
- A suitable charting library displaying updating candlesticks and corresponding volume.
- WebSockets for real-time communication.
- Visible market data source, data age, and feed status.
- Persistent market observations stored in SQLite.
- Retrieval and replay of recorded observations.
- Preservation of observation identity, source timestamps, receipt timestamps, revisions, and candle completion status.
- Correct handling of duplicate, revised, and out-of-order observations.
- Evidence of the data path from the live source through the backend to the chart and database.
- Evidence of unavailable-feed behavior.
- Documented database initialization and startup procedures.
- Current README, agent instructions, and design documentation.

CSV loading is insufficient as a substitute for the required live connection.

### Assignment 4.2 — Indicators, Simulated Trading, and Backtesting

The application must provide:

- Two simple moving averages of different lengths.
- Correct detection and visualization of SMA crossovers.
- A simulated trading account using the crossover strategy.
- Orders, fills, cash, positions, realized P&L, and unrealized P&L.
- Understandable trade history and account state.
- Documented simulated execution and accounting assumptions.
- Historical backtesting using only information available at each decision time.
- Backtest trades and resulting account performance.
- An explanation of backtesting results and their limitations.
- Verification of SMA and crossover calculations against a trusted reference.
- Comparison of batch and incremental indicator calculations.
- Correct handling of unfinished candles.
- Accounting verification against known examples.
- Browser tests and GitHub Actions automated checks.

### Assignment 4.3 — AI-Assisted Automated Trading and Interaction

The application must provide:

1. An application endpoint that asks an AI model for a BUY, SELL, or HOLD decision.
2. Relevant market observations, indicators, and simulated-account context supplied to the model.
3. Application-level checks before a model response can cause a simulated action.
4. An automated trading bot connected to the decision API and existing trading simulator.
5. An understandable relationship between the SMA crossover strategy and the AI decision.
6. Visible model decisions, explanations, actions taken or skipped, and resulting account state.
7. A chatbot grounded in the workstation's actual data and simulated activity.
8. A vision-language model that receives and interprets actual chart imagery.
9. Two-way real-time speech through a live API.
10. A demonstrated complete path from market observations to a checked model decision and simulated outcome.
11. Tests for invalid model responses, unavailable services, and audio-session failure.
12. Clear separation of mocked verification from live-provider observations.
13. Demonstration of actual live model and audio integrations.
14. Updated project documentation.
15. Verification from a clean checkout.
16. A combined demonstration and process screencast lasting 30 seconds to one minute.

All of these requirements must work together within the same application.

---

## 4. Initial repository inspection

Before modifying the project, determine:

- Existing frontend architecture and component structure.
- Existing FastAPI routes and services.
- SQLite schema and database initialization process.
- Yahoo Finance integration and WebSocket implementation.
- Charting library and indicator logic.
- Simulated account implementation.
- Order execution and accounting logic.
- Backtesting engine.
- Existing AI integrations, if any.
- Existing automated tests and CI workflow.
- Current design system.
- Current Git status, branch, remote repository, and previous submission commits.
- Available environment variables and configured API providers without exposing secret values.

The course specifies Vue, FastAPI, SQLite, and localhost operation. Preserve this architecture and bring any deviations into alignment where necessary.

Create or update:

`docs/requirements-traceability.md`

For every required behavior, track:

- Assignment section.
- Requirement.
- Existing implementation status.
- Relevant source file or component.
- Required implementation work.
- Verification method.
- Evidence location.
- Final status.

Use the following statuses:

- VERIFIED LIVE
- VERIFIED AUTOMATED
- VERIFIED MANUAL
- PARTIALLY VERIFIED
- BLOCKED
- NOT IMPLEMENTED

Do not mark requirements complete merely because a component exists.

---

# PHASE II — SYSTEM ARCHITECTURE

## 5. Required end-to-end integration

Build or complete the following connected architecture:

Yahoo Finance market observations
→ FastAPI market-data ingestion
→ validation and timestamp handling
→ SQLite persistence
→ candle formation
→ WebSocket broadcasting
→ Vue financial chart
→ SMA calculations
→ crossover detection
→ AI decision context
→ live AI decision model
→ structured response validation
→ deterministic trading policy
→ simulated order execution or skipped action
→ updated account and accounting records
→ persistent decision and trade history
→ AI chatbot, vision analysis, and live audio context.

Use a shared authoritative backend state.

The chart, simulated account, AI decision engine, chatbot, and audio system must not operate using unrelated copies of information.

The user must be able to trace a single trading decision from the original market observation through the resulting simulated account outcome.

Use stable identifiers to connect:

- Market observation.
- Candle.
- Indicator calculation.
- Strategy signal.
- AI decision.
- Validation result.
- Order.
- Fill.
- Account snapshot.

If the existing application has a suitable identifier system, extend it rather than replacing it.

Maintain a clear separation between:

- Market observations.
- Calculated indicators.
- AI-generated interpretations.
- Validated application decisions.
- Simulated execution outcomes.

The AI model is a decision-support component. It must never directly control the database, account balances, or execution engine.

---

# PHASE III — LIVE MARKET DATA AND INDICATORS

## 6. Preserve and verify Assignment 4.1

Audit the existing market-data layer and correct any issues before building additional AI functionality.

Yahoo Finance must remain the required live market-data source.

Verify that:

- A genuine Yahoo Finance connection exists.
- Incoming market updates are processed by the backend.
- Updates reach the frontend through WebSockets.
- The chart updates without a full page refresh.
- Market observations are stored in SQLite.
- Recorded observations can be retrieved and replayed.
- The application handles duplicate and out-of-order messages.
- Revised observations do not corrupt candle history.
- Source and receipt timestamps remain distinguishable.
- Data freshness is calculated from actual timestamps.
- Incomplete and completed candles remain distinguishable.

If Yahoo Finance data is delayed, display its actual age. Do not label frequently refreshed but delayed information as current real-time data.

The interface must clearly distinguish:

- Connected live feed.
- Delayed or stale data.
- Reconnecting feed.
- Unavailable feed.
- Recorded replay.
- Synthetic test fixtures.

Do not silently replace an unavailable live feed with generated market data.

If the stock market is closed, consider using a supported continuously traded instrument, such as BTC-USD, for the live demonstration while preserving the application's existing instrument selection.

Verify actual availability rather than assuming it.

Document limitations in Yahoo Finance's data coverage, volume semantics, and timing. Do not fabricate volume when the upstream source does not provide sufficient information.

---

## 7. Preserve and verify Assignment 4.2

Retain the existing SMA strategy and window lengths if they are already correctly implemented.

If the existing settings are missing or incorrect, use configurable fast and slow SMA periods, with reasonable defaults such as SMA 20 and SMA 50.

The simple moving average must equal the arithmetic mean of the closing prices over the last N bars.

Verify:

- Correct rolling-window calculation.
- Correct warm-up behavior.
- Upward crossover detection.
- Downward crossover detection.
- Equal-value edge cases.
- Incremental calculations matching batch calculations.
- Correct handling of duplicate and revised observations.
- Insufficient historical data.
- Completed versus unfinished candle behavior.

A bullish crossover occurs when the fast SMA transitions from at or below the slow SMA to above it.

A bearish crossover occurs when the fast SMA transitions from at or above the slow SMA to below it.

Do not generate repeated crossover events for every candle after the crossing.

An unfinished candle may produce a provisional visual signal, but provisional signals must not automatically trigger simulated trades under the default strategy.

The application must make this distinction visually and explain it in the design documentation.

Preserve the existing backtesting engine and verify it does not consume future information.

A backtest must document:

- Starting capital.
- Selected instrument.
- Historical date range.
- SMA window lengths.
- Execution assumptions.
- Fees and slippage, if modeled.
- Order sizing.
- Trade timing.
- Ending account value.
- Realized and unrealized P&L.
- Strategy limitations.

Address look-ahead bias, survivorship bias, and overfitting in the documentation.

A profitable backtest is not a grading requirement. Never manipulate historical results to create an artificially attractive return.

Keep deterministic SMA backtesting separate from live AI trading unless a genuinely reproducible AI backtesting mechanism is implemented.

---

# PHASE IV — AI PROVIDER ARCHITECTURE

## 8. Select and integrate appropriate AI services

The assignment requires four distinct AI capabilities:

1. Structured trading decisions.
2. Grounded text conversation.
3. Vision-language interpretation of chart imagery.
4. Two-way real-time audio.

These capabilities may share a provider or use separate providers.

First inspect existing provider configuration and determine which credentials and integrations are available.

Prefer an already-configured provider capable of supporting all required features. If selecting a new provider, prioritize reliable functionality, current documentation, minimal complexity, and reasonable cost.

Consult current official provider documentation before implementing endpoints, SDK methods, model identifiers, streaming protocols, or authentication.

Do not rely on potentially outdated model names or hallucinated SDK methods.

Implement a modular provider layer that separates:

- Decision generation.
- Text chat.
- Chart-image analysis.
- Live audio session management.

Use the existing application's conventions when naming modules.

Do not require unnecessary paid subscriptions or initiate unapproved paid service setup. Clearly identify unavoidable API usage costs and configuration requirements.

Store credentials exclusively through appropriately secured backend configuration or server-generated, short-lived client session credentials.

Maintain:

- `.env.example`
- `.gitignore`
- Provider setup instructions.
- Model configuration instructions.
- Missing-credential handling.
- Timeout and rate-limit handling.

Never expose permanent API keys in frontend JavaScript, committed files, logs, screenshots, evidence, or browser-accessible configuration.

---

# PHASE V — AI TRADING DECISION API

## 9. Implement the Decision API

Create a FastAPI application endpoint that requests a trading decision from a real AI model.

Use a route consistent with the existing architecture, such as:

`POST /api/ai/decision`

The backend must build the model context from authoritative application state rather than trusting arbitrary client-provided financial values.

Supply relevant information including:

### Market context

- Instrument and timeframe.
- Recent completed OHLCV observations.
- Most recent market price.
- Observation timestamps.
- Market-data source.
- Market-data freshness.
- Feed status.
- Candle completion status.

### Indicator context

- Fast SMA value and period.
- Slow SMA value and period.
- Current crossover signal.
- Previous crossover or indicator state.
- Whether a signal is provisional or confirmed.
- Optional additional existing indicators.

### Simulated-account context

- Available cash.
- Current holdings.
- Current position size.
- Average entry price.
- Buying power under the simulation rules.
- Account equity.
- Realized P&L.
- Unrealized P&L.
- Recent relevant simulated trades.
- Configured risk and position limits.

### Strategy context

- Permitted actions.
- The relationship between SMA signals and AI recommendations.
- Simulation-only restriction.
- Applicable account and execution constraints.
- Conditions requiring HOLD.

Use a concise model instruction that discourages speculation, unsupported observations, and unnecessary action.

The model must receive sufficient information to explain its decision without inventing market information.

---

## 10. Structured model response

Require a predictable, machine-readable response.

A suitable response schema is:

```json
{
  "action": "BUY",
  "confidence": 0.78,
  "rationale": "The completed candle confirms a bullish SMA crossover.",
  "signal_alignment": "ALIGNED",
  "risk_flags": []
}
```

The example is illustrative. Do not hardcode it as a real model response.

Use structured output capabilities where supported by the provider, combined with independent server-side validation.

Validate using Pydantic or an equivalent existing schema-validation mechanism.

Required validation:

- Action must be BUY, SELL, or HOLD.
- Confidence, if used, must be finite and between zero and one.
- Rationale must be present and within reasonable length limits.
- Signal alignment and risk flags must match supported schema values.
- Missing, invalid, or unexpected fields must be handled safely.
- The response must correspond to the correct instrument and decision context.
- The decision must remain applicable to the current authoritative market and account state.

Model confidence is a self-reported estimate. Do not display it as a scientifically calibrated probability of trading success.

The model must not determine arbitrary executable order parameters.

The application calculates permitted order quantity and execution details according to deterministic rules.

---

## 11. Decision validation and simulated risk controls

Before any model response can cause an action, validate it against the existing strategy and account constraints.

Check:

- Successful provider response.
- Valid response schema.
- Valid decision action.
- Sufficient indicator history.
- Acceptable data freshness.
- Completed candle status.
- Valid instrument.
- Confirmed strategy signal.
- Alignment with the configured strategy.
- Available simulated cash.
- Existing position availability.
- Maximum configured position size.
- Finite and positive execution price.
- Valid order quantity.
- No duplicate execution.
- No stale decision context.
- Automation-enabled state.

Use server-side idempotency and atomic account updates to prevent duplicate orders or inconsistent accounting.

If account state changes while a model request is pending, revalidate against current state before executing.

A rejected, malformed, stale, or unavailable model response must not cause an executed trade.

Use safe HOLD or SKIPPED behavior with a meaningful reason.

Examples:

- AI provider unavailable: SKIPPED.
- Invalid model response: REJECTED.
- Insufficient simulated funds: SKIPPED.
- Provisional crossover: SKIPPED.
- AI recommendation conflicts with strategy: SKIPPED.
- Duplicate decision: SKIPPED.
- Automation disabled: SKIPPED.

Maintain a clear distinction between the AI's proposed action and the application's final validated action.

---

# PHASE VI — AUTOMATED SIMULATED TRADING BOT

## 12. Integrate the Decision API with the trading engine

The automated trading bot must actually execute validated simulated decisions.

A decorative AI recommendation panel does not satisfy this requirement.

Implement the bot using a deterministic strategy policy.

Recommended default policy:

- A confirmed bullish SMA crossover can initiate an AI decision request.
- A confirmed bearish SMA crossover can initiate an AI decision request.
- An AI BUY decision aligned with a bullish crossover can produce a simulated buy.
- An AI SELL decision aligned with a bearish crossover can produce a simulated sell.
- An AI HOLD decision produces no order.
- Conflicting or invalid model decisions produce a skipped action.
- Provisional crossovers do not trigger automatic execution.
- Without an eligible signal, the system remains idle or records HOLD according to the documented strategy.

If the existing strategy provides a different valid policy, preserve or improve it and explain the reasoning.

Prevent API request loops. Trigger model evaluations only under appropriate conditions, use bounded concurrency, and avoid issuing redundant requests for the same signal.

Support:

- Enable automation.
- Pause automation.
- Visible bot status.
- Current strategy configuration.
- Most recent AI decision.
- Most recent validation result.
- Most recent executed or skipped action.
- An immediate way to stop automated simulated execution.

The bot should default to disabled on initial startup unless an existing documented setting justifies another behavior.

Pausing the bot must prevent pending AI responses from initiating new orders.

Do not introduce real brokerage execution, margin, leveraged positions, or short selling merely to increase feature count.

Reuse the existing simulated trading engine.

---

## 13. Decision and execution audit trail

Persist decision and execution records in SQLite.

At minimum, retain:

- Decision identifier.
- Associated market observation or candle identifier.
- Instrument.
- Relevant timestamps.
- Strategy signal.
- Sanitized model context or reproducible context reference.
- AI provider and model identifier.
- Live or mocked execution mode.
- AI-proposed action.
- AI rationale.
- Validation result.
- Rejection or skip reason.
- Final action.
- Associated simulated order and fill.
- Relevant account state before and after the action.

Protect secrets and unnecessary personal data.

If a model call fails, record the failure appropriately rather than fabricating a decision.

Provide an understandable decision inspector in the frontend that allows the user to trace the relationship between market information, AI interpretation, validation, and simulated outcomes.

---

# PHASE VII — GROUNDED AI CHATBOT

## 14. Implement a workstation-native AI assistant

Build a genuine conversational assistant connected to the actual application.

Do not implement a generic chatbot that knows nothing about the workstation.

The chatbot must receive relevant context from the backend, including:

- Selected instrument.
- Current market observations.
- Current indicator values.
- Recent crossover signals.
- Latest AI trading decision.
- Validation result.
- Simulated account balance.
- Current positions.
- Recent simulated trades.
- Relevant backtesting results when available.
- Data age and feed status.
- Current automation status.

Select relevant context for each request rather than sending the entire database indiscriminately.

The chatbot should accurately answer questions such as:

- Why did the bot buy this instrument?
- Why was the last trade skipped?
- What does the current SMA crossover mean?
- What are my simulated cash and equity?
- How much profit or loss is currently unrealized?
- Is the market data current or delayed?
- What was the last model decision?
- Why did the backtest produce this result?
- What would cause the bot to consider another trade?
- What is the difference between the provisional and confirmed signal?

The assistant must acknowledge unavailable information rather than inventing it.

The chatbot must remain read-only with respect to automated trade execution. Conversational responses must not bypass the validated decision API.

Implement:

- Conversation history.
- Loading or streaming-response states.
- Clear provider-error messages.
- Retry behavior.
- Suggested context-specific questions.
- Readable response formatting.
- A practical way to clear the conversation.
- Visible indication of which market or account context is being discussed.

Avoid generic marketing-style AI responses.

The assistant should provide concise explanations grounded in observable application behavior.

---

# PHASE VIII — CHART VISION INTEGRATION

## 15. Implement actual vision-language analysis

The assignment specifically requires a vision-language model that receives and interprets chart imagery.

Sending numerical market data to a text model and labeling the response as vision does not satisfy this requirement.

Implement a working chart-image capture and analysis pipeline.

The process should be:

1. The user selects an Analyze Chart action.
2. The application captures the actual currently rendered financial chart.
3. The image is converted into a supported format such as PNG or JPEG.
4. The image is transmitted through the appropriate backend/provider integration.
5. A vision-capable model receives the image.
6. The model returns an interpretation of visible chart characteristics.
7. The application displays the interpretation alongside the captured chart or chart context.

Use the existing chart library's supported screenshot or export mechanism where possible.

Ensure the captured chart includes relevant visible elements:

- Candlesticks.
- SMA lines.
- Price axis.
- Time axis.
- Volume when displayed.
- Crossover markers when present.

Verify the image contains actual chart content and is not blank or incomplete.

Supply additional metadata where helpful, including the instrument, timeframe, capture timestamp, and indicator legend.

Keep image-based observations distinguishable from numerical context supplied separately.

Vision analysis may discuss:

- Visible trend direction.
- Candle structure.
- Relative moving-average positions.
- Apparent crossovers.
- Changes in volume.
- Visible volatility.
- Uncertainty or limitations caused by the image.

Do not present visual estimates as exact calculated financial values.

Do not allow the vision model to bypass the structured trading decision and validation process.

Add:

- Analyze Chart control.
- Image-analysis loading state.
- Last analysis timestamp.
- Clear explanation of what image was analyzed.
- Error handling for failed captures and unavailable providers.
- A way to inspect the captured image used for analysis.

Record evidence proving an actual image was included in a live model request, without exposing credentials.

---

# PHASE IX — LIVE TWO-WAY AUDIO

## 16. Implement genuine real-time speech through a live API

This is a required feature and must not be treated as optional.

Build a functioning two-way real-time audio interaction between the user and an AI model through a supported live API.

The implementation must support:

- User microphone input.
- Audio transmission to a live model session.
- Model-generated spoken responses.
- Real-time or streaming conversational behavior.
- Context grounded in the current workstation.
- Session start and stop controls.
- Microphone permission handling.
- Connection and session failure handling.

Do not substitute:

- Browser text-to-speech alone.
- A prerecorded voice clip.
- A microphone animation with no live service.
- A fake audio waveform.
- A conventional text chatbot with a speech button that does not use a live conversational API.
- A mocked audio session presented as a live integration.

Use the provider's currently supported real-time audio transport, such as WebRTC or a supported bidirectional WebSocket connection.

If the provider uses browser-side sessions, establish them through securely issued ephemeral credentials where supported.

Implement a safe method for the audio model to access current application context.

The live audio assistant should answer questions about:

- Current instrument.
- Recent price movements.
- SMA crossover status.
- Latest AI decision.
- Why a simulated order was executed or skipped.
- Current simulated account state.
- Relevant backtesting information.

The voice assistant must not execute real or simulated orders directly. Any simulated order remains subject to the same validated trading pipeline.

### Audio interface requirements

Include:

- Start Voice Session.
- Stop Voice Session.
- Mute or microphone control.
- Connecting status.
- Connected status.
- Listening status.
- Responding status.
- Disconnected status.
- Meaningful error state.
- Transcript where the provider supports it.
- Accessible textual status indicators.

Use genuine session events and audio activity to drive the interface.

On session termination, release microphone resources and close relevant network connections.

Handle:

- Permission denied.
- Microphone unavailable.
- Missing credentials.
- Invalid session configuration.
- Network interruption.
- Provider timeout.
- Unexpected session closure.
- Audio playback failure.

The workstation should continue operating when audio is unavailable.

Verify that both user-to-model and model-to-user audio operate through a real session.

---

# PHASE X — PREMIUM PRODUCT DESIGN

## 17. Design identity

You are also acting as an elite principal design engineer specializing in complex, data-dense financial terminals and real-time visualization systems.

Maintain the established professional workstation aesthetic from Parts 4.1 and 4.2.

The application should feel inspired by the functional sophistication of:

- Bloomberg Terminal.
- TradingView.
- Institutional trading platforms.
- Proprietary quantitative research workstations.
- High-end financial analytics applications.

Use these as references for information hierarchy and interaction design. Do not directly copy proprietary branding or interfaces.

The goal is professional credibility, premium typography, restrained visual design, and high-density functionality.

### Hard design bans

- No generic AI-generated SaaS dashboard appearance.
- No excessive rounded cards.
- No `rounded-2xl` or similarly oversized corner radii.
- No playful illustrations.
- No unnecessary gradients.
- No neon glows.
- No oversized decorative headings.
- No bloated padding or whitespace.
- No pure neon green or red.
- No generic Bootstrap appearance.
- No excessive pills and decorative badges.
- No meaningless charts or fake statistics.
- No decorative controls that do nothing.
- No oversized AI branding.
- No animated distractions.
- No unnecessary 3D elements.

Follow existing ECC design rules and project-level visual standards where present.

Use sharp or subtly rounded corners, disciplined spacing, restrained colors, thin separators, compact financial typography, and deliberate alignment.

---

## 18. Workstation information architecture

Improve the existing layout rather than replacing it unnecessarily.

The primary workstation should make the following information easily accessible:

**Top market bar**

- Selected instrument.
- Current price.
- Relevant price movement.
- Timeframe.
- Feed status.
- Data age.
- Clearly visible simulation-only status.

**Primary chart**

- Candlesticks.
- Volume.
- Fast SMA.
- Slow SMA.
- Crossover markers.
- Executed simulated trade markers where appropriate.
- Provisional versus confirmed signals.
- Existing chart controls.
- Chart analysis control.

**Market and strategy panel**

- Indicator values.
- Current crossover state.
- Automation status.
- Current AI decision.
- Decision explanation.
- Validation status.
- Action taken or skipped.

**AI workspace**

Integrate the following into a coherent assistant experience:

- Text conversation.
- Chart vision analysis.
- Live voice session.

A compact tabbed or resizable panel is preferable to three oversized unrelated sections.

**Account and execution workspace**

- Cash.
- Equity.
- Positions.
- Realized P&L.
- Unrealized P&L.
- Simulated orders.
- Fills.
- Trade history.
- AI decision history.
- Backtesting results.

Financial values should use tabular numbers and consistent precision.

Use muted semantic colors alongside labels and icons so meaning is not communicated through color alone.

---

## 19. Decision trace visualization

Make the relationship between AI and the simulated account visually obvious.

Create a compact decision trace showing the actual recorded stages:

Market observation
→ SMA crossover
→ AI recommendation
→ application validation
→ simulated action
→ resulting account state.

For an executed trade, show the relevant signal, model decision, validation result, quantity, execution price, and account change.

For a skipped trade, show exactly why the action was skipped and confirm that no unintended order was executed.

The decision trace must be populated from genuine recorded events.

Do not hardcode a successful demonstration sequence into the production interface.

The user should be able to inspect previous decisions and understand what information was available at the time.

---

## 20. Accessibility and interaction quality

Prioritize a desktop-first workstation appropriate for the professor's localhost demonstration.

Ensure:

- Logical keyboard navigation.
- Visible focus states.
- Accessible names for interactive controls.
- Meaningful text alternatives.
- Appropriate contrast.
- Reduced-motion compatibility.
- Readable text at common laptop resolutions.
- No accidental horizontal page overflow.
- Stable chart sizing.
- Properly contained scrolling panels.
- Loading, empty, success, and failure states.
- Accessible status announcements where appropriate.

Test at least 1440×900 and 1280×800, plus a smaller laptop viewport.

Mobile development is not required. Do not spend significant time building a separate mobile application.

---

# PHASE XI — SECURITY, RELIABILITY, AND RESPONSIBLE SIMULATION

## 21. Security requirements

Review the application for:

- Exposed API keys.
- Committed `.env` files.
- Hardcoded secrets.
- Sensitive provider responses in logs.
- Unsafe client-provided trading parameters.
- Unvalidated request bodies.
- Insecure WebSocket or audio session configuration.
- SQL injection risks.
- Unsafe rendering of model-generated content.
- Prompt injection through external market content.
- Unbounded model requests.
- Unbounded chat history.
- Duplicate order execution.
- Race conditions in account updates.

Treat external market information, model responses, and conversational inputs as untrusted data.

The deterministic trading engine must remain the authority for account changes.

Use reasonable request limits, payload size limits, timeouts, and retry policies.

Do not retry actions in ways that may create duplicate simulated trades.

Keep simulation-only status visible throughout the application.

The application is an educational financial simulation, not a system for managing real investments.

---

## 22. Failure behavior

Every major integration must fail gracefully.

Implement and verify:

### Market feed unavailable

- Display unavailable or stale status.
- Preserve the last valid observation with its actual timestamp.
- Prevent automatic trading from invalid or stale information.
- Allow clearly labeled replay where available.

### Invalid AI model response

- Reject malformed or unsupported output.
- Prevent trade execution.
- Record the validation failure.
- Display an understandable reason.

### AI provider unavailable

- Preserve market visualization and existing account state.
- Display the provider failure.
- Do not manufacture a replacement live response.
- Safely skip the attempted automated action.

### Vision provider unavailable

- Preserve the chart.
- Display the failed analysis state.
- Allow a controlled retry.

### Audio session failure

- Display accurate session status.
- Release relevant resources.
- Provide recovery controls.
- Preserve text chat and market functionality.

### Database or execution failure

- Prevent inconsistent partial account updates.
- Record the failure.
- Ensure the user can distinguish rejected orders from successful fills.

Never hide an unavailable service behind a misleading success message.

---

# PHASE XII — AUTOMATED AND MANUAL VERIFICATION

## 23. Testing requirements

Build a meaningful automated test suite using the existing project's testing frameworks.

Do not inflate test counts with trivial assertions. Every test should support application correctness or a rubric requirement.

### Market-data tests

- Valid observation ingestion.
- Duplicate observations.
- Revised observations.
- Out-of-order observations.
- Timestamp preservation.
- Candle completion.
- Replay consistency.
- WebSocket broadcasting.
- Unavailable-feed handling.

### Indicator tests

- Known SMA calculations.
- Insufficient history.
- Batch versus incremental results.
- Bullish crossover.
- Bearish crossover.
- Equality edge cases.
- Duplicate signal prevention.
- Provisional versus confirmed signals.

### Simulated accounting tests

- Valid simulated buy.
- Valid simulated sell.
- Insufficient cash.
- Insufficient holdings.
- Invalid quantity.
- Average entry price.
- Realized P&L.
- Unrealized P&L.
- Partial position liquidation.
- Duplicate-order prevention.
- Atomic account updates.

Use known numerical examples and manually verified expected results.

### AI decision tests

- Valid BUY response.
- Valid SELL response.
- Valid HOLD response.
- Malformed JSON.
- Missing required fields.
- Invalid action.
- Invalid confidence.
- Unsupported response structure.
- Stale context.
- Provider timeout.
- Provider rate limiting.
- Provider unavailable.
- Conflicting strategy decision.
- Insufficient buying power.
- Provisional crossover.
- Duplicate decision.
- Automation disabled.
- Automation paused while a decision is pending.

### Chatbot tests

- Relevant workstation context included.
- Instrument context remains correct.
- Account values originate from actual backend state.
- Unavailable provider.
- Invalid or excessive request input.
- Read-only behavior.

### Vision tests

- Nonempty chart image capture.
- Supported image format.
- Image actually included in provider request.
- Invalid image handling.
- Unavailable provider.
- Visible analysis result.

### Audio tests

- Session initialization.
- Session credential failure.
- Permission denied.
- Session connection failure.
- Session termination.
- Resource cleanup.
- Disconnection handling.
- Correct UI state transitions.

Use mocks for deterministic failure tests.

Separately verify genuine live provider behavior.

---

## 24. Browser testing

Run the application in a real browser and perform actual user workflows.

Use the existing browser testing framework or Playwright if appropriate.

Test:

1. Application startup.
2. Instrument selection.
3. Chart updates.
4. Indicator visibility.
5. Account overview.
6. Replay mode.
7. Automated bot enable and disable.
8. AI decision generation.
9. Decision inspection.
10. Executed or skipped simulated outcome.
11. Trade history.
12. Backtesting.
13. Grounded text chat.
14. Chart capture and vision analysis.
15. Live audio controls.
16. Unavailable-provider states.
17. Responsive layout.
18. Keyboard interactions.
19. Browser console errors.
20. Relevant network failures.

Capture actual screenshots of key tested states.

Inspect the screenshots visually and correct:

- Clipping.
- Overflow.
- Poor information hierarchy.
- Misaligned financial values.
- Inaccessible controls.
- Excessive whitespace.
- Unreadable text.
- Broken panel sizing.
- Inconsistent colors.
- Missing loading or error states.

Do not assume the interface works because a production build succeeds.

---

## 25. Live integration evidence

Execute real provider smoke tests whenever credentials and network access permit.

Independently verify:

| Integration | Required live observation |
|---|---|
| Yahoo Finance | Genuine incoming market observation |
| WebSocket | Observation reaches the application |
| Decision API | Actual model returns a decision |
| Decision validation | Model response is checked by the application |
| Automated bot | Validated action executes or skips automatically |
| Simulated account | Outcome is reflected accurately in account state |
| Chatbot | Actual model answers using workstation context |
| Vision | Actual model receives and interprets chart imagery |
| Live audio | User speech reaches the model and a spoken response returns |

Capture sanitized evidence of the observed result, provider, model, timestamp, and relevant identifiers.

Explicitly distinguish:

- Live-provider verified behavior.
- Recorded market replay using a live AI provider.
- Mock-provider automated tests.
- Synthetic test fixtures.
- Manual verification.
- Unverified or blocked behavior.

A passing mocked provider test does not establish that the corresponding live integration works.

If credentials are missing, identify the exact configuration needed and leave that live requirement marked BLOCKED until verified.

Never call mocked integrations production-ready live functionality.

---

## 26. End-to-end demonstration scenario

Prepare a reliable demonstration that can be used during grading and the in-class presentation.

Use genuine recorded market observations if necessary to produce a reproducible confirmed SMA crossover.

Maintain a clearly labeled replay environment.

Prefer separating replay account activity from the normal live-mode simulated account so the demonstration does not contaminate existing records.

The complete scenario should demonstrate:

1. Market observations update the chart.
2. SMA values update.
3. A confirmed crossover appears.
4. The automated bot receives the eligible signal.
5. The Decision API requests a live AI response.
6. The response is validated.
7. A simulated action executes or is skipped.
8. The account and decision history reflect the correct outcome.
9. The chatbot explains the decision.
10. The vision model analyzes the visible chart.
11. The live audio assistant answers a spoken question about the workstation.

The scenario must not rely on hardcoded AI responses.

Prepare deterministic automated fixtures covering both executed and skipped outcomes. A live model may legitimately return HOLD, which is also a valid demonstrated outcome if the reasoning and unchanged account state are shown.

Do not repeatedly call the model just to obtain a preferred BUY decision.

---

# PHASE XIII — GITHUB ACTIONS AND CLEAN CHECKOUT

## 27. Continuous integration

Create or update the existing GitHub Actions workflow.

On pushes and appropriate pull requests, run relevant checks including:

- Backend dependency installation.
- Backend automated tests.
- Frontend dependency installation.
- Frontend linting, if configured.
- Frontend automated tests.
- Frontend production build.
- Browser smoke tests where practical.
- Database initialization or migration verification.

Use dependency lockfiles and reproducible environment instructions.

CI must not require exposed live API credentials.

Use clearly identified mock services or fixtures for automated provider tests.

Keep opt-in live smoke tests separate where necessary.

Do not disable previously passing tests to obtain a green workflow.

Resolve actual failures.

---

## 28. Clean checkout verification

The assignment explicitly requires verification from a clean checkout.

After implementation:

1. Inspect Git status.
2. Review changed files.
3. Verify ignored secrets and generated artifacts.
4. Commit the intended implementation and supporting documentation.
5. Create a genuinely separate clean checkout or fresh clone of the intended submission revision.
6. Install dependencies according to the README.
7. Initialize SQLite.
8. Run backend tests.
9. Run frontend tests and production build.
10. Start the application according to documented instructions.
11. Open the application in a browser.
12. Verify the essential workflows.
13. Record the actual results.

Use the remote GitHub repository when available and authorized.

Do not claim clean-checkout verification based solely on the original working directory.

Push the intended branch and commits to the existing authorized remote. Do not force-push or rewrite existing history.

If remote access is unavailable, report that explicitly and verify as much as possible from a separate local checkout.

The final submission must identify an actual verified Git commit.

---

# PHASE XIV — DOCUMENTATION AND ACADEMIC EVIDENCE

## 29. Required project documentation

Update existing documentation rather than creating unnecessary duplicate files.

The repository should contain the following documentation or clearly equivalent existing files:

```text
README.md
AGENTS.md
AI-USE.md
report.md
.env.example

docs/
  architecture.md
  data-flow.md
  database-schema.md
  indicators-and-strategy.md
  simulated-trading.md
  backtesting.md
  ai-integrations.md
  decision-validation.md
  testing-and-verification.md
  requirements-traceability.md
  evidence-log.md
  demo-script.md

.github/
  workflows/
    ci.yml
```

Use the existing project organization where appropriate.

Documentation must describe the application that actually exists.

Do not retain outdated planned features as though they have been implemented.

---

## 30. README.md

The README must explain:

- Project purpose.
- Main features.
- Technology stack.
- System architecture.
- Prerequisites.
- Installation commands.
- Environment configuration.
- Database initialization.
- Backend startup.
- Frontend startup.
- Test commands.
- Provider setup.
- Live and replay modes.
- Simulated trading behavior.
- Known limitations.
- Troubleshooting.

Commands must be verified against the actual repository.

A new user should be able to follow the instructions from a clean checkout.

---

## 31. AI integration documentation

Explain each AI capability separately.

For each one, document:

- Provider and model.
- Actual purpose.
- Information supplied.
- Request mechanism.
- Response format.
- Application validation.
- How the response reaches the user.
- Relevant source files.
- Failure behavior.
- Security considerations.
- Verification performed.
- Known limitations.

Include a concrete explanation of how SMA crossovers and AI trading decisions work together.

Identify exactly where the provider response is checked and exactly where simulated account state is modified.

---

## 32. AI-USE.md

The professor explicitly requires tool-and-model disclosure.

Accurately document:

- Coding agents used.
- Editors used.
- Models used.
- What each tool was used for.
- Changes in tool or model choice.
- Why changes were made.
- How generated code was reviewed and tested.
- Relevant limitations of the generated implementation.

Include the use of this master ChatGPT prompt and Codex implementation where applicable.

Distinguish development-time coding assistants from the runtime AI models powering the trading workstation.

Do not invent earlier tool usage or claim manual student review that has not happened. Mark historical details requiring my confirmation.

Do not conceal AI assistance.

---

## 33. Curated evidence log

Create or update `docs/evidence-log.md`.

The professor requires selected entries connecting the intended change, instruction, generated implementation, verification, resulting decision, and uncertainty.

Use entries with the following structure:

```markdown
## Evidence entry

Date:
Assignment requirement:
Intended change or question:
Relevant prompt excerpt:
Implementation files or commit:
Test or browser observation:
Observed result:
Decision taken:
Remaining uncertainty:
Evidence link:
```

Include meaningful evidence for:

- Repository audit.
- Decision API integration.
- Decision response validation.
- Automated trading.
- Context-grounded chat.
- Actual chart-image analysis.
- Live audio session.
- Failure handling.
- Clean checkout.
- Important interface design changes.
- Automated CI results.

Include at least one genuinely failed or revised implementation approach.

For that entry, explain:

- What was attempted.
- What actually failed or needed revision.
- How the problem was identified.
- What evidence supported the diagnosis.
- What was changed.
- Relevant generated code.
- How the revision was verified.

Do not fabricate an unsuccessful implementation for academic documentation.

Redact credentials, personal information, and private third-party content.

Do not submit an entire chat transcript.

---

## 34. Student code comprehension and ownership

Create a concise explanation in the existing documentation or a separate `docs/presentation-guide.md` that prepares me to explain the implementation during the in-class presentation.

Identify the actual files and functions responsible for:

- Yahoo Finance data ingestion.
- WebSocket updates.
- SQLite persistence.
- Candle formation.
- SMA calculation.
- Crossover detection.
- AI decision context.
- Live model requests.
- Response validation.
- Simulated order execution.
- Account accounting.
- Chatbot grounding.
- Chart image capture.
- Vision requests.
- Live audio sessions.

Explain these in plain English.

Include short, accurate answers to likely professor questions:

- How does market data reach your chart?
- Why did you choose your SMA windows?
- How do you handle unfinished candles?
- What does the AI actually receive?
- How do you prevent an invalid model response from executing a trade?
- How do the SMA strategy and AI work together?
- How do you calculate profit and loss?
- How do you avoid look-ahead bias?
- How do you know the vision model receives a real image?
- How does the real-time audio connection work?
- What happens when a provider fails?
- Which tests use mocks?
- What did you verify with live services?
- What was an important design decision?
- What did you change after encountering a problem?

Do not give me invented answers. Use the actual implemented code and actual verification results.

---

# PHASE XV — FINAL REPORT AND CANVAS SUBMISSION

## 35. Generate the final report.md

Create the final Canvas submission file named exactly:

`report.md`

The report must summarize:

1. What was completed.
2. Key design decisions.
3. Implementation of Assignment 4.3.
4. Continued integration with Parts 4.1 and 4.2.
5. Verification results.
6. Live-provider observations.
7. Mocked automated checks.
8. At least one genuine failure or revised approach.
9. Remaining limitations.
10. Supporting documentation and evidence.
11. GitHub repository URL.
12. Actual verified submission commit.
13. Accessible link to the combined demonstration video.

Suggested structure:

```markdown
# Assignment 4.3 — Live Market Workstation

## Project Information

GitHub repository:
Submitted commit:
Demonstration and process screencast:

## Completed Work

## AI Decision and Automated Trading

## Text, Vision, and Live Audio

## Key Design Decisions

## Verification and Results

## Failure Handling and Revised Approach

## Remaining Limitations

## Supporting Documentation
```

Write the report in a clear, natural undergraduate voice.

Avoid:

- Marketing language.
- Exaggerated technical claims.
- Excessive filler.
- Em dashes.
- Formulaic AI writing.
- Generic claims about innovation.
- Unsupported statements of success.
- Unnecessary repetition of the assignment instructions.

Use direct explanations of what the application does and how it was verified.

All supporting links should point to accessible repository files, preferably pinned to the verified submission revision.

Remember that a Markdown file cannot reliably contain its own final Git commit hash before that commit exists. Finalize the Canvas upload copy using the actual verified repository commit after the implementation has been committed. Do not invent a hash or claim a later modified revision was verified when it was not.

If the video has not been uploaded, use an unmistakable placeholder and mark the report as pending final submission.

Do not claim the report is fully submission-ready while its required video link is missing.

---

# PHASE XVI — COMBINED DEMONSTRATION VIDEO

## 36. Prepare a 30–60 second demonstration

The professor requires one combined demonstration and process screencast.

There is no separate process recording requirement.

Prepare a concise recording workflow targeting approximately 58 seconds.

Recommended sequence:

**0–6 seconds:** Show the workstation, Yahoo Finance source, feed status, candlesticks, and SMA indicators.

**6–16 seconds:** Show a confirmed crossover triggering the automated AI decision process.

**16–25 seconds:** Open the decision trace, display the model recommendation, validation, executed or skipped action, and resulting account state.

**25–34 seconds:** Ask the grounded chatbot why the bot made its last decision.

**34–42 seconds:** Show genuine chart-image analysis and the resulting vision interpretation.

**42–52 seconds:** Demonstrate an actual live audio exchange by asking a short question and allowing the model's spoken response to be heard.

**52–59 seconds:** Briefly identify an important design or verification decision, such as rejecting invalid AI responses or preventing unfinished candles from executing trades.

Rehearse the sequence using the actual application.

Adjust the timing based on actual provider latency.

If using recorded market replay, make its status visible and do not imply the replay is a current market feed.

Do not stage fake interactions or synthetic audio as genuine provider behavior.

Generate a precise narration script in `docs/demo-script.md`.

If actual screen recording capabilities are available, capture the real application and verify that its duration falls within the required range.

If recording or external video upload requires my involvement, provide exact steps and the final narration script.

The finished report must contain the accessible video URL, and the instructor must be able to access both the repository and video.

---

# PHASE XVII — FINAL RUBRIC AUDIT

## 37. Evaluate against the professor's six criteria

The professor uses a single 100-point fulfillment rubric.

Rating levels:

- Complete: 100 points.
- Strong: 85 points.
- Developing: 70 points.
- Limited: 50 points.
- Not evident: 0 points.

The following six criteria define how the project is evaluated. They are not six independently weighted graded items.

### Criterion 1 — Functionality and integration

Verify that all required behavior works in the running application and that the market data, indicators, simulation, backtesting, decision API, chatbot, vision, and live audio operate together.

### Criterion 2 — Code comprehension and ownership

Verify that relevant generated code can be explained and the data path can be traced through market observations, calculations, model context, decision checks, and simulated accounting.

### Criterion 3 — Specification and process

Verify that current design documentation, evidence logs, and the combined screencast explain decisions, verification, and implementation revisions.

### Criterion 4 — Domain responsibility and correctness

Verify that observations, replay, indicators, decisions, and simulated outcomes use information available at the relevant time.

Verify that simulation status, data limitations, and provider failures remain transparent.

### Criterion 5 — Testability and reproducibility

Verify that the application can operate without a live market using recorded data, automated checks support the claimed behavior, and the README supports startup from a clean checkout.

### Criterion 6 — Design and user experience

Verify that charts, signals, AI explanations, and account results are readable and connected.

Verify that the application communicates simulation status, data age, and failures.

### Audit procedure

For every criterion, provide:

- Current status.
- Relevant functionality.
- Implementation evidence.
- Test or browser evidence.
- Remaining issues.
- Required correction.
- Final verification result.

If any requirement is incomplete, fix it before declaring the assignment complete.

If a genuine external blocker remains, identify it clearly rather than assigning an unsupported perfect score.

---

# PHASE XVIII — FINAL SMOKE TEST

## 38. Conduct a complete final review

After all implementation work, act as a strict professor attempting to find reasons to deduct points.

Attempt to identify:

- Nonfunctional buttons.
- Missing integrations.
- Incorrect account values.
- Incorrect SMA calculations.
- Misleading data-freshness labels.
- Improper provisional signal handling.
- Duplicate trades.
- AI recommendations that never reach the trading engine.
- AI model output bypassing validation.
- Chart vision that does not receive imagery.
- Audio that is not genuinely real-time.
- Missing microphone cleanup.
- Chatbot responses disconnected from actual workstation data.
- Unhandled provider failures.
- Inaccurate backtest claims.
- Broken WebSocket reconnection.
- Incorrect database persistence.
- Missing automated tests.
- Failing CI.
- Broken clean-checkout instructions.
- Exposed secrets.
- Outdated documentation.
- Missing AI disclosure.
- Missing evidence of a revised approach.
- Incorrect Git commit references.
- Broken documentation links.
- Inaccessible repository or video.
- Generic, low-quality interface design.

Run tests again after making corrections.

Continue iterating until every unblocked requirement has been completed and verified.

---

# PHASE XIX — FINAL HANDOFF

## 39. Required final response

When you finish, provide a concise but comprehensive implementation handoff.

Use the following sections:

### A. Assignment completion status

State which required features are:

- Verified live.
- Verified through automated testing.
- Verified manually.
- Blocked or incomplete.

### B. Implementation summary

Explain the major changes made and how they satisfy Assignment 4.3.

### C. Verification results

Report actual:

- Backend test results.
- Frontend test results.
- Browser test results.
- Production build results.
- CI status.
- Live integration results.
- Clean-checkout results.

Do not fabricate counts or outcomes.

### D. Repository information

Provide:

- GitHub repository URL.
- Branch.
- Verified commit hash.
- Working-tree status.
- Push status.

### E. Rubric assessment

Evaluate the six official criteria and identify any remaining deduction risks.

### F. Application startup

Provide the exact commands required to launch the application.

### G. Submission file

Provide the exact location of the final `report.md`.

Identify whether it is ready for Canvas or still requires the video URL or another unresolved item.

### H. Demonstration instructions

Provide the final recording sequence and narration script.

### I. My remaining actions

Provide only the actions that genuinely require my involvement.

Ideally, these should be limited to:

- Supplying any missing required API credentials.
- Completing microphone-based verification if agent access is unavailable.
- Recording or uploading the final demonstration.
- Inserting the accessible video link.
- Uploading only `report.md` to Canvas.

---

## 40. Definition of done

The assignment is not complete until:

- The previous assignment functionality remains operational.
- The Vue, FastAPI, and SQLite application runs correctly.
- Yahoo Finance live market-data functionality is verified.
- Market observations are persistent and replayable.
- SMA indicators and crossovers are correct.
- Simulated trading and accounting are correct.
- Backtesting remains functional.
- A real AI decision model is integrated.
- Model responses undergo independent application validation.
- Automated simulated trading actually works.
- Executed and skipped decisions are understandable.
- The chatbot is grounded in actual workstation state.
- A real vision-language model analyzes actual chart imagery.
- A genuine two-way live audio integration works.
- Required failure cases have been tested.
- Mocked tests are distinguished from live-provider observations.
- Browser interaction has been verified.
- GitHub Actions checks are configured and run where available.
- A clean checkout has been verified.
- Project documentation reflects the actual implementation.
- AI-USE.md accurately discloses tools and models.
- The curated evidence log includes at least one genuine failure or revised approach.
- The repository URL and verified commit are established.
- The 30–60 second demonstration is recorded and accessible.
- The final report.md contains all required links.
- The instructor can access the repository and video.
- No real-money trading functionality exists.

Begin immediately by auditing the existing repository. Build the requirements traceability matrix, identify outstanding work, and proceed directly through implementation, verification, refinement, and final submission preparation.

Do not stop at a plan. Execute the assignment.