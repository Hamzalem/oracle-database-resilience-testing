import unittest
from copy import deepcopy
from scripts import ccc_network_policy as policy


class NetworkSafetyTests(unittest.TestCase):

    def setUp(self):
        self.now = 1000

        self.manifest = {
            "experiment_id": "a" * 32,
            "scenario": "network_disconnection",
            "toxic_name": None,
            "injection_intent": True,
            "armed_epoch": 950
        }

        self.proxy = {
            "name": "oracle-proxy",
            "upstream": "oracle-lab:1521",
            "listen": "[::]:21521",
            "enabled": True,
            "toxics": []
        }

    def action(self):
        return policy.decider_action(
            self.manifest, self.proxy, self.now
        )

    def test_no_manifest(self):
        self.manifest = None
        self.assertEqual(self.action(), "idle")

    def test_healthy_proxy(self):
        self.assertTrue(policy.proxy_sain(self.proxy))
        self.assertEqual(self.action(), "already_restored")

    def test_disconnection_recovery(self):
        self.proxy["enabled"] = False
        self.assertEqual(self.action(), "enable_proxy")

    def test_security_delay(self):
        self.manifest["armed_epoch"] = 990
        self.proxy["enabled"] = False
        self.assertEqual(self.action(), "wait")

    def test_invalid_experiment_id(self):
        self.manifest["experiment_id"] = "invalid"
        self.assertEqual(self.action(), "refuse")

    def test_unauthorized_proxy(self):
        self.proxy["upstream"] = "external-server:1521"
        self.assertEqual(self.action(), "refuse")

    def test_missing_injection_intent(self):
        self.manifest["injection_intent"] = False
        self.assertEqual(self.action(), "refuse")

    def test_unknown_toxic(self):
        self.proxy["toxics"] = [{"name": "unknown"}]
        self.assertEqual(self.action(), "refuse")

    def test_authorized_toxic_recovery(self):
        for scenario in ("network_latency", "connection_timeout"):
            with self.subTest(scenario=scenario):
                rule = policy.SCENARIOS[scenario]

                self.manifest["scenario"] = scenario
                self.manifest["toxic_name"] = rule["toxic_name"]

                self.proxy["toxics"] = [
                    deepcopy(rule["expected_toxic"])
                ]

                self.assertEqual(self.action(), rule["action"])

    def test_future_manifest(self):
        self.manifest["armed_epoch"] = 1100
        self.assertEqual(self.action(), "refuse")


if __name__ == "__main__":
    unittest.main()
