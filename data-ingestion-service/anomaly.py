from collections import deque

from config import HISTORY_WINDOW, Z_SCORE_THRESHOLD


class AnomalyDetector:
    def __init__(
        self,
        window_size: int = HISTORY_WINDOW,
        threshold: float = Z_SCORE_THRESHOLD,
    ):
        self.window_size = window_size
        self.threshold = threshold
        self._history: dict[str, dict[str, deque]] = {}

    @staticmethod
    def _calculate_z_score(data_window: deque) -> float:
        if len(data_window) < 2:
            return 0.0

        data = list(data_window)
        mean = sum(data) / len(data)
        variance = sum((x - mean) ** 2 for x in data) / len(data)
        std_dev = variance**0.5

        if std_dev == 0:
            return 0.0

        return (data[-1] - mean) / std_dev

    def check(self, device_id: str, readings: dict[str, float]) -> bool:
        """Returns True if any metric in readings is anomalous."""
        if device_id not in self._history:
            self._history[device_id] = {}

        is_anomaly = False
        for metric, value in readings.items():
            if metric not in self._history[device_id]:
                self._history[device_id][metric] = deque(
                    maxlen=self.window_size
                )

            self._history[device_id][metric].append(value)
            z_score = self._calculate_z_score(self._history[device_id][metric])

            if abs(z_score) > self.threshold:
                is_anomaly = True

        return is_anomaly
