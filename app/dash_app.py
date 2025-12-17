from __future__ import annotations

from typing import List

import dash
from dash import Dash, Input, Output, State, dcc, html
import pandas as pd
import plotly.graph_objs as go

from .alerts import alert_registry
from .analytics import compute_pair_analytics, summarise_pair
from .config import DEFAULT_SYMBOLS, TIMEFRAMES


def create_dash_app(requests_pathname_prefix: str = "/dash/") -> Dash:
    external_stylesheets: List[str] = [
        "https://cdnjs.cloudflare.com/ajax/libs/milligram/1.4.1/milligram.min.css",
    ]

    app = dash.Dash(
        __name__,
        requests_pathname_prefix=requests_pathname_prefix,
        external_stylesheets=external_stylesheets,
        suppress_callback_exceptions=True,
        title="Quant Pair Analytics",
    )

    timeframe_options = [{"label": tf.name, "value": tf.name} for tf in TIMEFRAMES]
    symbol_options = [{"label": s.upper(), "value": s.upper()} for s in DEFAULT_SYMBOLS]

    app.layout = html.Div(
        className="container",
        children=[
            html.H2("Real-time Pair Analytics Dashboard"),
            html.Div(
                className="row",
                children=[
                    html.Div(
                        className="column",
                        children=[
                            html.Label("Symbol A"),
                            dcc.Dropdown(
                                id="symbol-a",
                                options=symbol_options,
                                value="BTCUSDT",
                                clearable=False,
                            ),
                        ],
                    ),
                    html.Div(
                        className="column",
                        children=[
                            html.Label("Symbol B"),
                            dcc.Dropdown(
                                id="symbol-b",
                                options=symbol_options,
                                value="ETHUSDT",
                                clearable=False,
                            ),
                        ],
                    ),
                    html.Div(
                        className="column",
                        children=[
                            html.Label("Timeframe"),
                            dcc.Dropdown(
                                id="timeframe",
                                options=timeframe_options,
                                value="1m",
                                clearable=False,
                            ),
                        ],
                    ),
                    html.Div(
                        className="column",
                        children=[
                            html.Label("Z-score Window"),
                            dcc.Input(
                                id="z-window",
                                type="number",
                                min=10,
                                max=500,
                                step=1,
                                value=60,
                            ),
                        ],
                    ),
                ],
            ),
            html.H4("Summary Stats"),
            html.Div(id="summary-stats"),
            dcc.Tabs(
                id="tabs",
                value="tab-prices",
                children=[
                    dcc.Tab(label="Prices", value="tab-prices"),
                    dcc.Tab(label="Spread & Z-score", value="tab-spread"),
                    dcc.Tab(label="Rolling Correlation", value="tab-corr"),
                    dcc.Tab(label="Alerts & Export", value="tab-alerts"),
                ],
            ),
            html.Div(id="tab-content"),
            # hidden storage for processed data to enable CSV export
            dcc.Store(id="analytics-store"),
            dcc.Interval(id="refresh-interval", interval=5_000, n_intervals=0),
            dcc.Download(id="download-data"),
        ],
    )

    @app.callback(
        Output("analytics-store", "data"),
        Output("summary-stats", "children"),
        Input("refresh-interval", "n_intervals"),
        State("symbol-a", "value"),
        State("symbol-b", "value"),
        State("timeframe", "value"),
        State("z-window", "value"),
    )
    def update_analytics(_, sym_a, sym_b, timeframe, z_window):
        try:
            if not sym_a or not sym_b or sym_a == sym_b:
                return {}, "Select two distinct symbols."

            # Ensure z_window has a sensible default if the input is empty/None
            if not z_window:
                z_window = 30

            result = compute_pair_analytics(sym_a, sym_b, timeframe, z_window)
            if result is None:
                return {}, "Waiting for sufficient data..."

            summary = summarise_pair(result)
            latest_ts = summary.get("latest_timestamp", "N/A")
            latest_spread = summary.get("latest_spread")
            latest_z = summary.get("latest_zscore")
            hedge = summary.get("hedge_ratio")
            adf_p = summary.get("adf_pvalue")
            latest_corr = summary.get("latest_corr")

            # Evaluate alerts on latest z-score
            if latest_z is not None and latest_ts != "N/A":
                alert_registry.evaluate(latest_ts, latest_z, sym_a, sym_b)

            # Keep summary text simple (plain string) to avoid any component
            # type validation issues in Dash.
            lines = [
                f"Latest timestamp: {latest_ts}",
                f"Hedge ratio (A vs B): {hedge:.4f}" if hedge is not None else "Hedge ratio: N/A",
                f"Latest spread: {latest_spread:.4f}" if latest_spread is not None else "Spread: N/A",
                f"Latest z-score: {latest_z:.2f}" if latest_z is not None else "Z-score: N/A",
                (
                    f"Rolling correlation: {latest_corr:.3f}"
                    if latest_corr is not None
                    else "Rolling correlation: N/A"
                ),
                (
                    f"ADF p-value on spread: {adf_p:.4f}"
                    if adf_p is not None
                    else "ADF p-value on spread: N/A"
                ),
            ]
            summary_text = "\n".join(lines)

            return result.to_dict(), summary_text
        except Exception as exc:  # pragma: no cover - defensive
            # Surface a friendly error message to the UI instead of a 500
            return {}, f"Error computing analytics: {exc}"

    @app.callback(
        Output("tab-content", "children"),
        Input("tabs", "value"),
        State("analytics-store", "data"),
    )
    def render_tab(tab, data):
        if not data:
            return html.Div("No analytics yet.")

        spread = pd.Series(data["spread"])
        z = pd.Series(data["zscore"])
        prices_a = pd.Series(data["prices_a"])
        prices_b = pd.Series(data["prices_b"])
        corr = pd.Series(data["corr_rolling"])

        spread.index = pd.to_datetime(spread.index)
        z.index = pd.to_datetime(z.index)
        prices_a.index = pd.to_datetime(prices_a.index)
        prices_b.index = pd.to_datetime(prices_b.index)
        corr.index = pd.to_datetime(corr.index)

        if tab == "tab-prices":
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=prices_a.index, y=prices_a, name="Price A"))
            fig.add_trace(go.Scatter(x=prices_b.index, y=prices_b, name="Price B"))
            fig.update_layout(
                xaxis_title="Time",
                yaxis_title="Price",
                hovermode="x unified",
            )
            return dcc.Graph(figure=fig)

        if tab == "tab-spread":
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=spread.index, y=spread, name="Spread"))
            fig.add_trace(
                go.Scatter(
                    x=z.index,
                    y=z,
                    name="Z-score",
                    yaxis="y2",
                    line=dict(color="orange"),
                )
            )
            fig.update_layout(
                xaxis_title="Time",
                yaxis_title="Spread",
                yaxis2=dict(
                    title="Z-score",
                    overlaying="y",
                    side="right",
                ),
                hovermode="x unified",
            )
            return dcc.Graph(figure=fig)

        if tab == "tab-corr":
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=corr.index, y=corr, name="Rolling Corr"))
            fig.update_layout(
                xaxis_title="Time",
                yaxis_title="Correlation",
                hovermode="x unified",
                yaxis=dict(range=[-1, 1]),
            )
            return dcc.Graph(figure=fig)

        if tab == "tab-alerts":
            alerts = alert_registry.list_alerts()
            alert_rows = [
                html.Tr(
                    [
                        html.Td(a.id),
                        html.Td(f"{a.symbol_a}-{a.symbol_b}"),
                        html.Td(a.threshold),
                        html.Td(a.direction),
                        html.Td("Yes" if a.active else "No"),
                        html.Td(a.last_triggered_ts or "-"),
                    ]
                )
                for a in alerts
            ]
            return html.Div(
                [
                    html.H5("Z-score Alerts"),
                    html.Div(
                        className="row",
                        children=[
                            html.Div(
                                className="column",
                                children=[
                                    html.Label("Threshold"),
                                    dcc.Input(
                                        id="alert-threshold",
                                        type="number",
                                        value=2.0,
                                        step=0.1,
                                    ),
                                ],
                            ),
                            html.Div(
                                className="column",
                                children=[
                                    html.Label("Direction"),
                                    dcc.Dropdown(
                                        id="alert-direction",
                                        options=[
                                            {"label": "Z > threshold", "value": "above"},
                                            {"label": "Z < threshold", "value": "below"},
                                        ],
                                        value="above",
                                        clearable=False,
                                    ),
                                ],
                            ),
                            html.Div(
                                className="column",
                                children=[
                                    html.Button(
                                        "Create Alert",
                                        id="create-alert-btn",
                                        n_clicks=0,
                                        className="button-primary",
                                    ),
                                    html.Button(
                                        "Download CSV",
                                        id="download-btn",
                                        n_clicks=0,
                                        style={"marginLeft": "0.5rem"},
                                    ),
                                ],
                            ),
                        ],
                    ),
                    html.H6("Existing Alerts"),
                    html.Table(
                        [
                            html.Thead(
                                html.Tr(
                                    [
                                        html.Th("ID"),
                                        html.Th("Pair"),
                                        html.Th("Threshold"),
                                        html.Th("Direction"),
                                        html.Th("Active"),
                                        html.Th("Last triggered"),
                                    ]
                                )
                            ),
                            html.Tbody(alert_rows or [html.Tr(html.Td("No alerts defined yet.", colSpan=6))]),
                        ]
                    ),
                ]
            )

        return html.Div("Unknown tab.")

    @app.callback(
        Output("download-data", "data"),
        Input("download-btn", "n_clicks"),
        State("analytics-store", "data"),
        prevent_initial_call=True,
    )
    def download_csv(n_clicks, data):
        if not data:
            return dash.no_update
        df = pd.DataFrame(
            {
                "spread": pd.Series(data["spread"]),
                "zscore": pd.Series(data["zscore"]),
            }
        )
        csv = df.to_csv(index_label="timestamp")
        return dict(content=csv, filename="pair_analytics.csv")

    @app.callback(
        Output("create-alert-btn", "children"),
        Input("create-alert-btn", "n_clicks"),
        State("symbol-a", "value"),
        State("symbol-b", "value"),
        State("alert-threshold", "value"),
        State("alert-direction", "value"),
        prevent_initial_call=True,
    )
    def create_alert(n_clicks, sym_a, sym_b, threshold, direction):
        if not threshold or not direction:
            return "Create Alert"
        alert_registry.create_zscore_alert(sym_a, sym_b, float(threshold), direction)
        return "Alert Created"

    return app



