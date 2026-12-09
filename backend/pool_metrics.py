from prometheus_client.core import GaugeMetricFamily


class OraclePoolCollector:

    def __init__(self, pool_getter):
        self.pool_getter = pool_getter

    def collect(self):

        try:
            pool = self.pool_getter()

            busy = pool.busy
            opened = pool.opened
            maximum = pool.max
            minimum = pool.min

            if not 0 <= busy <= opened <= maximum or maximum <= 0:
                raise ValueError("Invalid pool snapshot")

        except Exception:
            yield GaugeMetricFamily(
                "ccc_oracle_pool_metrics_available",
                "Pool metrics collection availability",
                value=0
            )
            return

        metrics = [
            ("metrics_available", "Pool metrics collection availability", 1),
            ("busy", "Busy Oracle connections", busy),
            ("opened", "Opened Oracle connections", opened),
            ("max", "Maximum pool capacity", maximum),
            ("min", "Minimum pool capacity", minimum),
            ("idle", "Opened idle connections", opened - busy),
            ("remaining_capacity", "Maximum capacity minus busy connections", maximum - busy),
            ("utilization_ratio", "Pool utilization ratio", busy / maximum),
            ("saturated", "Pool saturation indicator", int(busy == maximum)),
        ]

        for name, description, value in metrics:
            yield GaugeMetricFamily(
                f"ccc_oracle_pool_{name}",
                description,
                value=value
            )
