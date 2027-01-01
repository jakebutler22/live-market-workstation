# QQQ five-minute paper-week follow-up

User request, December31,2026:

> have it paper trade 24/7 for the next week on QQQ on 5-minute candles instead of 1-minute, in a paper account and run a backtest

Implementation keeps the existing SMA5/20 long-only simulated strategy, uses a separate account/database, disables model/broker calls, bounds authorization to seven days, and monitors continuously with execution restricted to fresh regular-session observations. See `docs/qqq-week.md` for the actual run window, limitations and completed backtest. Existing assignment submissions remain unchanged.
