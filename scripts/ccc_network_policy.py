import math
import re

SECURITY_DELAY = 45

SCENARIOS = {
    "network_latency": {
        "toxic_name": "ccc_network_latency_150ms",
        "expected_toxic": {
            "name": "ccc_network_latency_150ms",
            "type": "latency",
            "stream": "downstream",
            "toxicity": 1.0,
            "attributes": {
                "latency": 150,
                "jitter": 0
            }
        },
        "action": "remove_latency"
    },
    "network_disconnection": {
        "toxic_name": None,
        "expected_toxic": None,
        "action": "enable_proxy"
    },
    "connection_timeout": {
        "toxic_name": "ccc_connection_timeout",
        "expected_toxic": {
            "name": "ccc_connection_timeout",
            "type": "timeout",
            "stream": "downstream",
            "toxicity": 1.0,
            "attributes": {
                "timeout": 0
            }
        },
        "action": "remove_timeout"
    }
}


def autorisation_valide(manifest, now):

    if not isinstance(manifest, dict):
        return False

    scenario = manifest.get("scenario")

    if not isinstance(scenario, str):
        return False

    if scenario not in SCENARIOS:
        return False

    identifiant = manifest.get("experiment_id")
    timestamp = manifest.get("armed_epoch")

    return (
        isinstance(identifiant, str)
        and re.fullmatch(r"[0-9a-f]{32}", identifiant)
        is not None
        and "toxic_name" in manifest
        and manifest["toxic_name"]
        == SCENARIOS[scenario]["toxic_name"]
        and manifest.get("injection_intent") is True
        and type(timestamp) in (int, float)
        and math.isfinite(timestamp)
        and 0 < timestamp <= now
    )


def identite_proxy_valide(proxy):

    return (
        isinstance(proxy, dict)
        and proxy.get("name") == "oracle-proxy"
        and proxy.get("upstream") == "oracle-lab:1521"
        and proxy.get("listen") == "[::]:21521"
        and type(proxy.get("enabled")) is bool
        and isinstance(proxy.get("toxics"), list)
    )


def proxy_sain(proxy):

    return (
        identite_proxy_valide(proxy)
        and proxy["enabled"] is True
        and proxy["toxics"] == []
    )


def etat_perturbation(manifest, proxy, now):

    if not autorisation_valide(manifest, now):
        return "refuse"

    if not identite_proxy_valide(proxy):
        return "refuse"

    if proxy_sain(proxy):
        return "already_restored"

    scenario = manifest["scenario"]
    politique = SCENARIOS[scenario]

    if scenario == "network_disconnection":

        if (
            proxy["enabled"] is False
            and proxy["toxics"] == []
        ):
            return "enable_proxy"

        return "refuse"

    if (
        proxy["enabled"] is True
        and proxy["toxics"] == [
            politique["expected_toxic"]
        ]
    ):
        return politique["action"]

    return "refuse"


def decider_action(manifest, proxy, now):

    if manifest is None:
        return "idle"

    action = etat_perturbation(
        manifest, proxy, now
    )

    if action == "refuse":
        return action

    if now - manifest["armed_epoch"] < SECURITY_DELAY:
        return "wait"

    return action
