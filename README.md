## Quant Pair Analytics Dashboard

This repository contains a small but complete prototype of a real‑time pair‑trading analytics dashboard built for the evaluation assignment.

The app ingests **live tick data from Binance**, stores it in **SQLite**, computes a set of **pair analytics** (hedge ratio, spread, z‑score, ADF p‑value, rolling correlation, basic stats), and exposes them via a **FastAPI backend** and an interactive **Dash + Plotly** frontend.

### 1. Quick start

**Prerequisites**

- Python 3.11+ (tested on 3.12)
- Internet access (for Binance WebSocket and CDN stylesheets)

**Setup**

```bash
pip install -r requirements.txt
```

**Run**

```bash
python main.py
```

Then open `http://localhost:8000` in your browser. The root FastAPI route redirects to the Dash dashboard at `/dash/`.

On first run the app will create a local SQLite database file `ticks.db` in the project root and start ingesting live trades from Binance.

---

### 2. Architecture overview

High‑level components:

- **Data ingestion**
  - `BinanceIngestionService` in `app/ingestion.py` connects to `wss://stream.binance.com:9443/ws`.
  - Subscribes to trade streams for a configurable universe of symbols (default: `BTCUSDT`, `ETHUSDT`, `BNBUSDT`, `XRPUSDT`).
  - For each trade message it extracts `{symbol, event time, price, qty}` and calls `store_tick(...)`.

- **Storage**
  - `app/models.py` defines a minimal `Tick` SQLAlchemy model.
  - `app/storage.py` provides:
    - `init_db()` – creates tables in `ticks.db`.
    - `store_tick()` – inserts a single tick in a short‑lived transaction.
    - `get_recent_ticks()` – queries recent ticks for one or more symbols over a configurable lookback.
  - SQLite’s transaction journal is visible as `ticks.db-journal` appearing/disappearing as transactions commit.

- **Analytics**
  - Implemented in `app/analytics.py`.
  - Pipeline:
    1. `get_recent_ticks()` loads recent ticks for a symbol pair.
    2. Ticks are converted to a pandas DataFrame and resampled to timeframe buckets:
       - `1s` → per‑second bars (`1S`)
       - `1m` → per‑minute bars (`1min`)
       - `5m` → per‑5‑minute bars (`5min`)
    3. For each symbol, per‑bucket **last price** and **sum of quantity** are computed.
    4. The pair is aligned on timestamps and the following are computed:
       - **Hedge ratio** via OLS: `price_A ~ const + β * price_B`.
       - **Spread**: `spread = price_A − β * price_B`.
       - **Rolling z‑score** of the spread using a configurable window.
       - **ADF test** (Augmented Dickey–Fuller) on the spread for stationarity p‑value.
       - **Rolling correlation** between the two price series.
    5. Results are packaged into a `PairAnalyticsResult` with a JSON‑serialisable `to_dict()`.

- **Alerts**
  - `app/alerts.py` defines an in‑memory `AlertRegistry` for simple **z‑score threshold alerts**:
    - User specifies pair, threshold, and direction (`above` / `below`).
    - On each analytics refresh the latest z‑score is checked and matching alerts are marked as triggered.
  - In a production system this would move into a dedicated alerting service or persistent store.

- **Backend API**
  - `app/server.py` builds the FastAPI application:
    - `/` – redirect to `/dash/`.
    - `/api/symbols` – list of configured symbols.
    - `/api/timeframes` – supported timeframes.
    - `/api/pair-analytics` – JSON endpoint mirroring the analytics used by the dashboard.
  - The Dash app is mounted under `/dash` using `WSGIMiddleware`, so alternative frontends can be added later without changing core logic.

- **Frontend (Dash + Plotly)**
  - Defined in `app/dash_app.py`.
  - Layout:
    - Controls:
      - Symbol A / Symbol B dropdowns.
      - Timeframe dropdown (`1s`, `1m`, `5m`).
      - Z‑score window numeric input.
    - Summary stats panel.
    - Tabs:
      - **Prices** – overlay line chart of both prices.
      - **Spread & Z‑score** – dual‑axis chart with spread and z‑score.
      - **Rolling Correlation** – time series correlation plot.
      - **Alerts & Export** – z‑score alert creation, alert table, CSV export button.
    - `dcc.Interval` every 5s:
      - Triggers `update_analytics`, which:
        - Pulls latest analytics via `compute_pair_analytics`.
        - Stores a serialised version in `dcc.Store` (`analytics-store`).
        - Updates the summary text and evaluates alerts.
  - Charts support zoom, pan, and hover via Plotly’s built‑in interactions.

See `docs/architecture.drawio` and the exported PNG/SVG for a visual view of these components and data flows.

---

### 3. How timeframe and z‑score window work together

- **Timeframe** controls **aggregation granularity**:
  - `1s` → 1‑second bars (high‑frequency micro moves).
  - `1m` → 1‑minute bars (short‑term intraday).
  - `5m` → 5‑minute bars (slower, smoother view).
- **Z‑score window** controls **lookback length** for mean and volatility of the spread.
  - Small window → fast, noisy z‑score; more frequent but less stable signals.
  - Larger window → smoother, more stable z‑score; fewer but more robust signals.
- The combination determines how much real time is needed before analytics appear and how “fast” a mean‑reversion signal is.

---

### 4. Extensibility and design choices

- **Loose coupling**
  - Ingestion, storage, analytics, and presentation are kept in separate modules with small interfaces:
    - Ingestion only calls `store_tick()`.
    - Analytics only depends on `get_recent_ticks()` and pandas/statsmodels.
    - The API and Dash app treat analytics as a black box (`compute_pair_analytics` and `summarise_pair`).
- **Easy to swap data sources**
  - To ingest from a different venue (e.g., CME futures, REST API, CSV), implement a new ingestion module that normalises into the same tick schema and calls `store_tick()`.
  - Analytics and frontend would work unchanged.
- **Easy to add analytics**
  - New indicators or statistics can be added by:
    - Extending `PairAnalyticsResult`.
    - Computing additional series inside `compute_pair_analytics`.
    - Surfacing them in the API and wiring new Plotly charts / controls in Dash.
- **Scaling considerations**
  - For higher volume / more symbols:
    - Swap SQLite for Postgres or a time‑series DB.
    - Move ingestion to separate processes and use a message queue / stream.
    - Introduce caching for recent analytics per pair/timeframe.
  - The current layout keeps these concerns isolated so scaling doesn’t require a rewrite.

---

### 5. Development & testing notes

- **Running locally**
  - Start with `python main.py` and keep the terminal open to monitor logs (WebSocket reconnects, ingest status).
  - Use the browser DevTools console if you need to inspect Dash network calls.
- **Data export**
  - The **Alerts & Export** tab exposes a **Download CSV** button which exports spread and z‑score for the currently selected pair and timeframe.
- **Limitations**
  - Alerts are stored in‑memory only (lost on restart).
  - No historical backfill; analytics are based on data accumulated since the process started.
  - ADF p‑values on very small samples are noisy and should be treated qualitatively rather than as a strict test.

---

### 6. ChatGPT / LLM usage

See `CHATGPT_USAGE.md` for a short note on how large language models were used while building this assignment.


