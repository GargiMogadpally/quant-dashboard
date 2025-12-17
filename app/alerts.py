from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class ZScoreAlert:
    id: int
    symbol_a: str
    symbol_b: str
    threshold: float
    direction: str  # "above" or "below"
    active: bool = True
    last_triggered_ts: str | None = None


class AlertRegistry:
    """
    In-memory registry of simple alerts.

    For this assignment we keep alerts in process; in a production setting
    this would likely live in a durable store or specialised alerting service.
    """

    def __init__(self) -> None:
        self._alerts: Dict[int, ZScoreAlert] = {}
        self._next_id = 1

    def create_zscore_alert(
        self,
        symbol_a: str,
        symbol_b: str,
        threshold: float,
        direction: str,
    ) -> ZScoreAlert:
        aid = self._next_id
        self._next_id += 1
        alert = ZScoreAlert(
            id=aid,
            symbol_a=symbol_a.upper(),
            symbol_b=symbol_b.upper(),
            threshold=threshold,
            direction=direction,
        )
        self._alerts[aid] = alert
        return alert

    def list_alerts(self) -> List[ZScoreAlert]:
        return list(self._alerts.values())

    def disable(self, alert_id: int) -> None:
        if alert_id in self._alerts:
            self._alerts[alert_id].active = False

    def evaluate(self, ts_iso: str, zscore_value: float, symbol_a: str, symbol_b: str) -> List[ZScoreAlert]:
        """
        Evaluate alerts for the given pair at a particular z-score value.
        Returns alerts that have just triggered.
        """
        triggered: List[ZScoreAlert] = []
        for alert in self._alerts.values():
            if not alert.active:
                continue
            if (
                alert.symbol_a == symbol_a.upper()
                and alert.symbol_b == symbol_b.upper()
            ):
                if alert.direction == "above" and zscore_value is not None and zscore_value > alert.threshold:
                    alert.last_triggered_ts = ts_iso
                    triggered.append(alert)
                elif alert.direction == "below" and zscore_value is not None and zscore_value < alert.threshold:
                    alert.last_triggered_ts = ts_iso
                    triggered.append(alert)
        return triggered


alert_registry = AlertRegistry()



