# BTC Pattern Study Trading Bot

Phase **1A** research stack: load multi-source BTC history, detect a loose versioned bull pennant plus five indicator families (Detzel-style price-above-MA lengths count as separate labeled tests), measure forward outcomes (fees, baselines, context slices, FOMC/CPI policy comparison, look-alike filter), and explore results on a React dashboard and read-only MCP server. **No paper/live order placement in this phase** — seams are left for Phase 1B.

Repo: [github.com/liquidloose/trading-bot](https://github.com/liquidloose/trading-bot) (private).

## Quick start

**Local (no Tailscale)** — publishes Postgres `5432` and app `8000`:

```bash
cp .env.example .env
docker compose -f docker-compose.yml -f docker-compose.local.yml up --build
```

Then open `http://localhost:8000/` (dashboard), `/admin/`, `/api/docs`, MCP at `/mcp/`.

**Home server (Tailscale only, no published ports):**

```bash
cp .env.example .env   # set TS_AUTHKEY, secrets, MCP_ACCESS_TOKEN
docker compose up --build
```

**Import a small sample & run the study** (inside the app container or a local venv with Postgres):

```bash
# --limit without --start loads the most recent bars (not 2011). Or pass --start/--end.
python manage.py import_bars bitstamp --timeframe 4h --limit 500 --mark-primary
# python manage.py import_bars bitstamp --timeframe 4h --start 2024-01-01 --end 2024-06-01 --mark-primary
python manage.py import_fear_greed --limit 30
python manage.py seed_events
python manage.py ensure_db_roles   # safe if app user isn't a superuser; prints manual SQL if needed
python manage.py run_study
```

**Native Postgres note:** if `ensure_db_roles` cannot `CREATE`/`ALTER` the readonly role, run the printed SQL once as a superuser. Grants use `ALTER DEFAULT PRIVILEGES FOR ROLE <app_user>` so future tables stay readable by the MCP role.

**Tests / lint (CI mirrors this):**

```bash
cd backend && pip install -r requirements.txt && ruff check . && pytest
cd frontend && npm install && npm run build
```

Verified free data coverage (dates checked 2026-12-08) is summarized in [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).

---

# Bitcoin Trading Bot — Build Spec v3 (approved decisions inlined)

Previous version: `trading-bot-spec.v2.md`.

**Terms used below**
- **Bar (or candle):** a price summary for one slice of time, such as 4 hours. It records the open, high, low and close prices, plus trading volume.
- **Bull pennant:** a chart pattern: a steep rise over a short run of bars (the "pole"), then a pause where the top trendline falls and the bottom trendline rises (two lines closing in on each other), then a breakout upward.
- **Log return:** the difference between the log of two prices. For small moves it is almost the same as the percent change. Unlike plain percents, log returns add up cleanly: a 10% rise followed by a 10% drop comes out slightly negative instead of zero.
- **Moving average:** the average closing price over the last N bars. It smooths out noise so you can see the trend.
- **RSI (Relative Strength Index):** a 0–100 score of how fast the price has risen or fallen lately. Above ~70 is usually called "overbought" (risen too fast) and below ~30 "oversold" (fallen too fast).
- **Backtest:** a replay of a pattern or rule over past prices to see how it would have done.
- **Slippage:** the gap between the price you expected and the price you actually got when the order filled.
- **Take-profit / stop-loss:** percentage exits. Sell if the price rises a set percent (take the profit) or falls a set percent (cut the loss).
- **MCP server:** a small service that lets other bots (here, Aaron Quantz and Macro Desk) look up data through a standard set of questions. Read-only in this spec.

---

## 1. Goal
Build a Python bot that studies chart patterns in Bitcoin history, measures what usually happens next, and then trades the patterns that hold up. It starts on Alpaca paper trading with BTC/USD, and later, with your go-ahead, can put a small amount of real money to work. You can watch it from a dashboard and over Tailscale.

## 2. Decisions
- **Approach:** a **pattern study**, not a weighted score of indicators. The bot finds a pattern in history, measures what happened next, and only then trades the ones that hold up. The first pattern is a **bull pennant on 4-hour bars**. Other bullish setups plug in through the same find / measure / slice framework (section 3.2).
- **Purpose:** to learn how this works, and eventually to make money. It is an experiment either way. The bot trades fully automatically, with no approval for each trade.
- **Platform:** Alpaca, using its official Python SDK `alpaca-py`.
  - A paper account already exists (fake $100k). If the fake balance runs low, the paper account can be reset in Alpaca.
  - Paper trades are **$100 per buy** (a notional order: you name the dollar amount, not the number of coins).
  - Exits are **percentage-based** (take-profit and stop-loss). The percentages come from the backtest results, not from a guess up front.
  - Later, a small cash-only live account. Your own Bitcoin holdings stay completely separate, and the bot never gets keys or access to them.
  - Live trading needs **all three**: an explicit config switch, separate live API keys, and your go-ahead.
- **Market:** BTC/USD only. Buy and sell only: no shorting, no leverage. Trade **24/7, weekends included**. Reports show weekend trades separately.
- **Context, not votes:** Fear & Greed (at every timeframe), RSI and moving-average trend are **filters** on a pattern (does this pennant work better in fear? in a downtrend?), not votes that get added into a score.
- **History:** the study aims to use Bitcoin's full price history, not just Alpaca's recent window (section 4.1).
- **Storage:** Postgres in Docker using the `pgvector/pgvector` image. pgvector powers the "past moments like now" search (section 6).
- **App stack:** Django + Django Ninja (you already use Django). Django admin is the back office. Tables are created and changed through Django migrations. Vectors are stored with pgvector-python's Django `VectorField`.
- **Hosting:** Docker Compose on your home server, reachable over Tailscale, with no open ports.
- **Risk limits** are enforced in code, and the strategy cannot override them. Secrets live in `.env`, which is never committed.
- **Logging:** every decision and its reason is stored in Postgres.
- **Notifications:** the bot calls a private webhook that posts into your Grok Bot app chat on trades, risk-limit hits, and stops.
- **Log vs dollar prices:** log returns are used only behind the scenes, to compare shapes and to measure rises in percent terms. **Trading uses real dollar prices**: $100 buys, and exits a set percent above or below the price we paid.

### Approved defaults (Ronald)
- Forward measurement window: **12 bars** (2 days on 4h) — also the default hold if neither exit is hit.
- Paper position limit: **up to 3** simultaneous $100 positions.
- Phase 1 indicator signals: **golden cross (50/200)**, **RSI bullish divergence**, **Bollinger squeeze breakout**, **MACD bullish cross**, and **price above MA** (Detzel et al. 2021 — [SSRN 3115846](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3115846)): long/in-market while close is above the N-period SMA; entry when price crosses back above it. MA length is configurable (`PRICE_ABOVE_MA_LENGTHS`, default 20/50/100/200); **each length is a separate labeled test** (multiple comparisons).
- FOMC/CPI handling: **undecided**. The backtest compares **trade normally** vs **halt new buys on event days (keep exits)** vs **reduced size** side by side; the results decide. Do not pick one policy up front.

## 3. How the pattern study works
For each pattern (starting with the 4-hour bull pennant):

1. **Lock the definition first.** Write an exact, code-level definition *before* anyone looks at results. Changes to the definition are versioned and logged, so we can see if a later tweak quietly made the numbers look better.
2. **Find every match in history** and **draw each one on a price chart**, so you can check that the code is seeing the same pattern you would.
3. **Measure what happened next.** For each detection, record the price change over the next N bars (default **12**), the best gain along the way, the worst drop, and whether it was a winner after costs. Costs are about **0.5% round-trip** (Alpaca's 0.25% taker fee on the buy and again on the sell) plus a slippage allowance.
4. **Compare against a random baseline.** Bitcoin went up over a lot of the last several years, so almost any buy can look good. The real test is whether the pattern beats entering at **random 4-hour moments** over the same stretch, using the same holding and exit rules.
5. **Slice by context, as filters.** Does the pattern work better when Fear & Greed is at an extreme, when RSI is low or high, when the moving-average trend is up or down, on weekdays vs weekends, in different market eras, or by its own shape measurements (section 3.1)? Every slice reports **how many cases it has**. Slices with too few cases are greyed out and are not used to set rules.
6. **Choose the rules, then confirm.** Use the results to pick when to buy and the percentage take-profit and stop-loss. Then run those exact rules on a **held-out final stretch of history** that was never used for tuning.
7. **Report:** how many times the pattern appeared, win rate after fees, average and median return, worst loss, and how it compared with the random baseline and with buying and holding BTC.

The same pattern-detector and exit rules then run live against new bars, with Alpaca (paper first) placing the orders (**Phase 1B**).

### 3.1 The pennant definition (rise over run)
- **Pole:** a steep percent rise over a short run of 4-hour bars.
- **Pennant:** after the pole, two trendlines that close in on each other: a falling top line and a rising bottom line.
- **Breakout:** price closing above the top line.
- The definition is **locked and versioned** as in step 1.
- **The detector is deliberately loose.** It catches the whole range of shapes that still count as a bull pennant, so we can see which kinds work best. For every detection it records:
  - pole rise %
  - pole length in bars
  - pennant length in bars
  - how tightly the lines converge
  - volume drop during the pennant
  - breakout strength
- **Shape comparison:** the dashboard plots returns against these measurements, for example a heatmap of pole steepness against pennant length. If shape doesn't matter, the heatmap looks flat. If it does, a sweet-spot zone shows up.
- **Guard against luck:** with enough squares, a few will look great by chance. We pick a **broad zone with plenty of cases**, not the single best square, and **confirm it on the held-out period** before the live bot uses it.

### 3.2 More bullish setups
Pennants are the starting point, not the only candidate. These all plug into the same find / measure / slice framework, and each gets its **own random baseline and held-out pass**. The more patterns we test, the more will look good by luck, so nothing counts as working until it passes both.

- **Chart patterns:** bull flag, ascending triangle, falling wedge, cup and handle, double bottom, inverse head and shoulders, and a breakout from a sideways range on high volume.
- **Indicator signals** (pure math, easy to code exactly): Phase 1 includes **golden cross (50/200)**, **MACD bullish cross**, **RSI bullish divergence**, **Bollinger squeeze breakout**, and **price above MA(N)** (Detzel et al. 2021). Default lengths 20, 50, 100, 200 on 4h bars — each length is its own pattern key (`price_above_ma_20`, …) so multiplicity is explicit.
- **Candlestick signals** (one to three bars): bullish engulfing, hammer, morning star.

**Phase 1** includes the pennant plus the five indicator families above as something to compare it against. Other chart patterns follow one at a time in Phase 2.

## 4. Data and storage

### 4.1 Price history
- **Main series for pennants:** 4-hour bars. Daily and 1-hour bars are stored too, for context and later patterns.
- **Alpaca:** crypto history via `alpaca-py` `CryptoHistoricalDataClient` **without API keys**. Verified BTC/USD start for the unauthenticated feed: **2021-01-01**. Native 1h and 4h work. (Marketing “~5 years” is wider than what the keyless client returned in the 2026-12-08 probe.)
- **Older history needs other sources:**
  - **Mt. Gox archives (2011-04 through early 2014):** surviving trade records (`MtGox2014Leak` `trades.zip`). Messy, and the exchange was later found to have fake volume. Live bitcoincharts `mtgoxUSD.csv.gz` was unreachable (502/timeout) during verification — load from an offline CSV path.
  - **Bitstamp:** daily from **2011-08-18**; 1h/4h available by **2011-10-01**; clean, widely used history; native OHLC including 4h.
  - **Coinbase public data from 2015-07-20.** No native 4h — aggregate from 1h.
  - **Alpaca (from 2021-01-01 on the keyless feed).**
- **How they're combined:** each source is stored separately with a `source` column. We check that sources agree where they overlap, then pick one **primary series** (default Bitstamp).
- **Eras:** history is tagged by era (such as the early thin-market years, the 2021 boom, the 2022 bust). The dashboard can show whether pennants behaved differently in the early years, when a single trader could move the price.
- **Exact coverage** details: see [`docs/DATA_SOURCES.md`](docs/DATA_SOURCES.md).

### 4.2 Other data
- **Fear & Greed (alternative.me):** `https://api.alternative.me/fng/?limit=0` returns the full daily history back to **2018-02-01**, free and with no key. Values come back as text, so the loader converts them to numbers. A few dates are missing, so readings are looked up by date, never by position in the list. **Slices by Fear & Greed only cover 2018 onward**; the pattern study itself can use the full history.
- **Event calendar (Phase 1):** known FOMC decision days and CPI release days. The backtest compares three policies side by side (trade normally / halt new buys on event days while keeping exits / reduced size). **No single policy is chosen in code** — the results decide.
- **Logged as context only, no voting:** daily BTC ETF flows (history starts January 2024), stablecoin supply, and funding rates. Alpaca doesn't offer perpetual futures, so funding-rate data would have to come from a futures exchange's public history (**source still open**). Tested as a filter later, not in Phase 1A.

### 4.3 Loading and tables
- **Bulk import:** bars are loaded with Postgres `COPY` (bulk load), not one row at a time through Django's ORM.
- **Postgres tables (Phase 1):**
  - `bars`: source, symbol, timeframe, time, open, high, low, close, volume.
  - `fear_greed`: day, value 0–100, label.
  - `events`: FOMC, CPI and similar calendar dates.
  - `context_series`: ETF flows, stablecoin supply, funding rates, and later similar series.
  - `pattern_definitions`: each locked, versioned pattern definition.
  - `detections`: each pattern found, which definition version produced it, its shape measurements (section 3.1), and a link to its chart.
  - `outcomes`: what the price did after each detection, including the sliced results and sample counts.
  - `windows`: shape fingerprints for the similarity search, stored as pgvector vectors (section 6).
  - `lookalike_checks`: each live pre-trade look-alike check and what it would have decided (section 6.2).
  - `decisions` (the trade journal): why it bought, sold, held or skipped, plus fills and fees.
  - `orders`: what we sent to Alpaca and what filled (**Phase 1B**).
  - `backtest_runs`: definition version, date range, settings and the report from section 3.

## 5. Dashboard (Phase 1)
- **Front end:** React + Vite. **TradingView Lightweight Charts** for candlesticks and drawn detections. **Recharts** for comparison charts and heatmaps.
- **Back end:** Django + Django Ninja. Django admin is the back office for browsing and fixing data.
- **Views:**
  - **Detections:** each pattern found, drawn on the price chart with its pole, trendlines and breakout.
  - **Results:** average move, win rate after fees, and sample count per slice, next to Random (per period).
  - **Compare:** 2–3 filters or patterns side by side.
  - **Shape heatmap:** e.g. pole steepness vs pennant length.
- **Every view shows:** the sample count, **Random** for the same period (random buys; vs Random delta), and a label saying whether the result is from the **tuning** period or the **held-out** period. Thin slices are greyed out.
- Reachable only over the tailnet (or localhost with the local compose override).

## 6. Similarity search ("find past moments like now")
Each window of recent bars becomes a shape fingerprint (a pgvector vector):
- **Log returns relative to the window's start**, so the price level doesn't matter: a window from 2015 can match one from today.
- **A volatility reading**, so a quiet market and a wild one that draw the same shape don't match.
- **The Fear & Greed value.**

**Keeping matches honest:**
- **No duplicates from overlap.** Matches are thinned so no two come from within a set minimum number of bars of each other. Otherwise one past episode shows up as several "similar moments."
- **No look-ahead.** Windows whose "what happened next" period hasn't finished are left out, so no result counts an outcome that wasn't known yet.

### 6.1 Backtesting the look-alike check
The check itself is tested. In the replay, each past moment searches **only the history that existed before it**. The report shows results **with and without** the look-alike check side by side, over the same period, so we can see whether skipping bad matches made money or just cut the number of trades.

### 6.2 Live pre-trade look-alike check
When a pennant fires live, before the bot buys (**Phase 1B**):
1. Turn the recent bars into the same fingerprint and pull the closest past matches from pgvector.
2. Work out how many of those matches went up, their average move, and how many there were.
3. Skip the trade if most of the look-alikes lost money, or if there are too few of them.

- The check is saved with the trade and included in the alert, for example: **"pennant found, 23 look-alikes, 61% went up"**.
- It **starts in record-only mode on paper**: it logs what it would have decided but doesn't block trades, until the backtest in 6.1 shows it helps.

## 7. MCP server (read-only)
- **What it is:** a read-only MCP server mounted alongside Django in the same ASGI process, using the official MCP Python SDK (`MCPServer` in SDK v2).
- **What it answers:**
  - price bars and Fear & Greed for a date range
  - the list of pennant detections and slice results
  - the "find past moments like now" similarity search
- **Limits:**
  - It connects to Postgres as a **separate read-only database role**.
  - It has **no Alpaca keys**.
  - It cannot change settings or place trades.
  - Reachable only over Tailscale (or localhost locally), plus an access token.
- **Users:** the Aaron Quantz and Macro Desk bots.

## 8. Risk limits, fees and orders
These are hard limits in code. The pattern study cannot override them.
- **Max dollars per order** (paper starts at $100 per buy).
- **Max position size:** up to **3** simultaneous $100 paper positions.
- **Daily loss cap:** once losses for the day hit the cap, trading stops until the next day.
- **Kill switch:** a setting or flag that stops all trading immediately.
- **Mode guard:** paper is the default. Live needs the live config switch, live keys and your go-ahead.
- **Fees in tests and on paper:** Alpaca's live crypto tier 1 is **0.15% maker** / **0.25% taker**. Backtests subtract about 0.5% round-trip (taker on both sides) plus slippage. Alpaca's paper account apparently does not charge crypto fees, so **our code subtracts the same fees from paper results** too, or the paper scorecard will look better than live trading would.
- **Alpaca orders:** crypto supports `market`, `limit` and `stop_limit`, and only `gtc` or `ioc` time-in-force. Default order type and exact slippage used in live paper (**Phase 1B**) remain to be confirmed against live paper fills; backtests use configurable `SLIPPAGE_BPS` (default 5).
- **Secrets:** API keys live in `.env` on the server, and `.env` is git-ignored. Phase 1A does **not** require Alpaca account keys for market data.

## 9. Hosting, Tailscale and notifications
- **Docker Compose on the home server, with these containers:**
  - `db`: the `pgvector/pgvector` image.
  - `app`: Django + Django Ninja back end, the dashboard files, and the read-only MCP server in the same process.
  - `bot`: the pattern study, the trading loop, backtests, and the live look-alike check (**trading loop is Phase 1B**; study commands run via `app` management commands in 1A).
  - `tailscale`: a `tailscale/tailscale` container. `db` and `app` join it as sidecars with `network_mode: service:tailscale`.
- **No ports are published to the internet.** Postgres, the dashboard and the MCP server are reachable only over your tailnet.
- **Local override:** `docker-compose.local.yml` disables Tailscale networking and publishes ports for laptop/CI use.
- **Notifications:** the bot calls a private webhook that posts into your Grok Bot app chat when it trades, hits a risk limit, or stops (**Phase 1B**).

## 10. Phases
- **Phase 1A (this PR): full history loaders + pennant/indicator study + dashboard + MCP.** No order placement.
- **Phase 1B:** Run the bot on the Alpaca paper account, 24/7, with the risk limits, fee-adjusted journal, chat notifications, and look-alike check in record-only mode.
- **Phase 2:**
  - More chart patterns one at a time + look-alike check switched on (if it earned it).
  - **Year-by-year stability of the best pennant shape zone** (edge decay): does the sweet-spot from tuning keep working in later years, or does it fade?
  - **Computer-discovered shapes:** cluster the pgvector fingerprints, then hold any discovered “shape that works” to the **strictest held-out check** (no peeking; multiplicity-aware).
  - Funding rates as a possible context filter.
- **Phase 3:** small live account, only with your explicit go.

## 11. Open questions — resolved / remaining
1. Forward bars after each pennant (and default hold): **resolved — 12 bars.**
2. Max simultaneous paper positions: **resolved — up to 3.**
3. FOMC/CPI pause vs shrink: **resolved as “compare all three; results decide.”** Backtest reports trade-normally, halt-new-buys, and reduced-size side by side.
4. Phase 1 indicator set: **resolved — golden cross, RSI bullish divergence, Bollinger squeeze breakout, MACD bullish cross, and price-above-MA (Detzel; multiple labeled lengths).**
5. Remaining: default live order type for Phase 1B; exact live slippage vs model; funding-rate public source; Mt. Gox live CSV mirror when bitcoincharts is down.
