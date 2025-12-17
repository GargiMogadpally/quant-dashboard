## ChatGPT / LLM Usage Transparency

I used ChatGPT (via the Cursor IDE integration) as a **coding assistant** while building this assignment. The model was not used to generate any trading ideas or production strategies; it was used purely as a development accelerator.

### How it was used

- **Project scaffolding**
  - Helped design a modular layout separating ingestion, storage, analytics, API, and frontend (`app/ingestion.py`, `app/storage.py`, `app/analytics.py`, `app/server.py`, `app/dash_app.py`).
  - Generated initial FastAPI + Dash boilerplate and the `main.py` entrypoint.

- **Implementation assistance**
  - Drafted the Binance WebSocket ingestion loop using the `websockets` library.
  - Suggested SQLAlchemy session patterns and the `Tick` ORM model.
  - Provided template code for pandas resampling, OLS regression (hedge ratio), z‑score, ADF test, and rolling correlation using `statsmodels` and `pandas`.
  - Helped wire Dash callbacks, Plotly charts, and the CSV download/export functionality.

- **Debugging and iteration**
  - Assisted in diagnosing:
    - SQLAlchemy `DetachedInstanceError` by adding `expire_on_commit=False`.
    - Dash callback 500 errors and `dcc.Store` serialisation issues by converting pandas series to `{timestamp_iso: float}` mappings.
  - Helped reason about how timeframe and z‑score window length affect how much data is needed before analytics appear.

- **Documentation**
  - Helped structure and draft this `README.md` and `CHATGPT_USAGE.md`.

### Prompts (high‑level)

The main prompt categories used were:

- “Design a small FastAPI + Dash application for pair‑trading analytics using Binance WebSocket data.”
- “Implement a Binance WebSocket ingestion service that stores ticks in SQLite via SQLAlchemy.”
- “Compute hedge ratio via OLS, spread, rolling z‑score, ADF p‑value, and rolling correlation for a pair of symbols using pandas and statsmodels.”
- “Why is Dash returning a 500 callback error and how can we serialize pandas data for `dcc.Store`?”
- “Explain how timeframe and z‑score window affect required history and signal behaviour.”

All generated code and explanations were reviewed and, where needed, manually edited and adapted to fit the assignment requirements and my own design choices.


