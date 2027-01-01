# QQQ five-minute paper-week evidence

Request: [exact follow-up](../../../../prompts/06-qqq-paper-week.md). Operating notes: [docs/qqq-week.md](../../../../docs/qqq-week.md). This is a separate experiment, not a replacement submission report.

| Evidence | What was observed |
|---|---|
| [runtime.json](runtime.json) | Actual Yahoo quote identity/source and receipt times; matching SQLite five-minute candle/version; flat $10,000 paper account; detached supervisor and idle-sleep assertion; induced backend termination/recovery preserving account and deadline. |
| [running.jpg](running.jpg) | Actual local QQQ5m LIVE interface, paper account and bounded session status. |
| [backtest-summary.json](backtest-summary.json) | Genuine saved Yahoo1,681-bar result, configuration/checksum/range, independent Decimal accounting identities, volume-quality counts. |
| [backtest.jpg](backtest.jpg) | Actual HISTORICAL UI result; live account remains isolated. |
| [checks.json](checks.json) | Local deterministic/numerical/build results and the genuine initialization failure/fix. |
| [hosted-actions.json](hosted-actions.json) | Successful push-triggered Linux checks for exact verification revision508e4fb, including five development and five production browser checks; prior application8d5427f run retained. |

The source-to-database observation is an actual **after-hours** quote, not a synthetic regular-session fill. Source availability may expire during quiet/closed periods. A healthy local backend and a running paper supervisor do not mean Yahoo is currently receiving. No QQQ regular-session fill or future week of uptime has been observed yet.

Deterministic synthetic checks cover trading/session/deadline/restart edge cases. Historical bars are genuine YahooHTTP results, with final-close availability explicitly assumed. Neither fixture tests nor the historical run prove live future execution. Raw cumulative counters never become QQQ interval volume.

A real failure was retained: the initial macOS login job stalled before script entry (root cause unverified). It was removed in favor of a detached parent process; no OS security settings changed. The separate browser regression check initially passed, then repeated runs stalled during DOMContentLoaded despite HTTP responses; final resolution/results are recorded in verification notes.

Existing 4.1/4.2/4.3 reports, original recordings and archived captures are unchanged. No API key or private payload is included here.

[Separate clean checkout](clean-checkout.json) passed fresh installs, database/init/start/backtest/restart,152 backend tests / 75 subtests, numerical comparison and build. Local Mac browser checks remain **PARTIALLY VERIFIED**: development and production navigation stalled before assertions. Hosted Linux checks passed. [Actual production backtest](production-backtest.jpg) and [original connected live monitor](active-monitor.jpg) were observed manually; a duplicate slow reconnect tab was closed.
