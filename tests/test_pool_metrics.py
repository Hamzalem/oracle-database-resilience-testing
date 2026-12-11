import unittest
from types import SimpleNamespace
from backend.pool_metrics import OraclePoolCollector


class PoolMetricsTests(unittest.TestCase):

    def metrics(self, busy, opened, maximum=5, minimum=1):
        pool = SimpleNamespace(
            busy=busy,
            opened=opened,
            max=maximum,
            min=minimum
        )

        return self.collect(lambda: pool)

    def collect(self, getter):
        return {
            sample.name: sample.value
            for metric in OraclePoolCollector(getter).collect()
            for sample in metric.samples
        }

    def test_idle_pool(self):
        m = self.metrics(0, 1)

        self.assertEqual(m["ccc_oracle_pool_metrics_available"], 1)
        self.assertEqual(m["ccc_oracle_pool_busy"], 0)
        self.assertEqual(m["ccc_oracle_pool_idle"], 1)
        self.assertEqual(m["ccc_oracle_pool_utilization_ratio"], 0)
        self.assertEqual(m["ccc_oracle_pool_saturated"], 0)

    def test_partial_utilization(self):
        m = self.metrics(2, 3)

        self.assertEqual(m["ccc_oracle_pool_busy"], 2)
        self.assertEqual(m["ccc_oracle_pool_idle"], 1)
        self.assertEqual(m["ccc_oracle_pool_remaining_capacity"], 3)
        self.assertAlmostEqual(m["ccc_oracle_pool_utilization_ratio"], 0.4)
        self.assertEqual(m["ccc_oracle_pool_saturated"], 0)

    def test_saturated_pool(self):
        m = self.metrics(5, 5)

        self.assertEqual(m["ccc_oracle_pool_utilization_ratio"], 1)
        self.assertEqual(m["ccc_oracle_pool_saturated"], 1)
        self.assertEqual(m["ccc_oracle_pool_idle"], 0)
        self.assertEqual(m["ccc_oracle_pool_remaining_capacity"], 0)

    def test_unavailable_pool(self):
        self.assertEqual(
            self.collect(lambda: None),
            {"ccc_oracle_pool_metrics_available": 0}
        )

    def test_invalid_snapshot(self):
        for busy, opened, maximum in (
            (6, 5, 5),
            (-1, 1, 5),
            (2, 6, 5),
            (0, 0, 0)
        ):
            with self.subTest(busy=busy, opened=opened, maximum=maximum):
                self.assertEqual(
                    self.metrics(busy, opened, maximum),
                    {"ccc_oracle_pool_metrics_available": 0}
                )


if __name__ == "__main__":
    unittest.main()
