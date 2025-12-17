"""
Application package for the quant dashboard.

The package is structured into a few main modules:
- config: configuration and symbol/timeframe settings
- models & storage: SQLAlchemy models and DB helpers
- ingestion: Binance WebSocket ingestion service
- analytics: quantitative computations on stored data
- alerts: simple rule-based alert evaluation
- dash_app: Dash UI definition
- server: FastAPI app factory and integration with Dash
"""


