"""Independent network recovery - Local laboratory."""

import argparse
import math
import re
import time

from urllib.request import ProxyHandler, build_opener
import json

PROXY_URL = "http://127.0.0.1:8474/proxies/oracle-proxy"
TOXIC_NAME = "ccc_network_latency_150ms"

SECURITY_DELAY = 45

EXPECTED_TOXIC = {
    "name": TOXIC_NAME,
    "type": "latency",
    "stream": "downstream",
    "toxicity": 1.0,
    "attributes": {
        "latency": 150,
        "jitter": 0
    }
}


def lire_proxy():
    client = build_opener(ProxyHandler({}))

    with client.open(PROXY_URL, timeout=5) as response:
        return json.load(response)


def autorisation_valide(manifest, now):
    return policy.autorisation_valide(manifest, now)


def proxy_valide(proxy):

    return (
        isinstance(proxy, dict)
        and proxy.get("name") == "oracle-proxy"
        and proxy.get("upstream") == "oracle-lab:1521"
        and proxy.get("listen") == "[::]:21521"
        and proxy.get("enabled") is True
        and isinstance(proxy.get("toxics"), list)
    )


def decider_action(manifest, proxy, now):
    return policy.decider_action(manifest, proxy, now)



from pathlib import Path
from urllib.request import Request
from urllib.error import HTTPError

if __package__:
    from .ccc_shutdown_coordination import verrou_docker
else:
    from ccc_shutdown_coordination import verrou_docker

if __package__:
    from . import ccc_network_policy as policy
else:
    import ccc_network_policy as policy

ROOT = Path(__file__).resolve().parent.parent
WATCHDOG_DIR = ROOT / "results" / "watchdog"

MANIFEST_NAME = "network_latency.rescue.json"
LOCK_NAME = "network_recovery.coordination"


def supprimer_latence():

    client = build_opener(ProxyHandler({}))

    requete = Request(
        PROXY_URL + "/toxics/" + TOXIC_NAME,
        method="DELETE"
    )

    try:
        with client.open(requete, timeout=8) as response:
            if response.status not in (200, 204):
                raise RuntimeError("Suppression non confirmee")

    except HTTPError as erreur:
        if erreur.code != 404:
            raise


def reactiver_proxy():

    client = build_opener(ProxyHandler({}))

    requete = Request(
        PROXY_URL,
        data=json.dumps({"enabled": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with client.open(requete, timeout=8) as response:

        if response.status != 200:
            raise RuntimeError("Reactivation non confirmee")


def supprimer_timeout_toxic():

    client = build_opener(ProxyHandler({}))

    requete = Request(
        PROXY_URL + "/toxics/ccc_connection_timeout",
        method="DELETE"
    )

    try:

        with client.open(requete, timeout=8) as response:

            if response.status not in (200, 204):
                raise RuntimeError("Suppression non confirmee")

    except HTTPError as erreur:

        if erreur.code != 404:
            raise


def executer_secours(
    dossier=WATCHDOG_DIR,
    lire=lire_proxy,
    supprimer=supprimer_latence,
    horloge=time.time,
    *,
    reactiver=reactiver_proxy,
    supprimer_timeout=supprimer_timeout_toxic
):

    dossier = Path(dossier)

    with verrou_docker(dossier / LOCK_NAME):

        manifest = lire_manifest(dossier)

        if manifest is None:
            return "idle"

        now = horloge()

        if not autorisation_valide(manifest, now):
            return "refuse"

        proxy = lire()

        action = decider_action(manifest, proxy, now)

        operations = {
            "remove_latency": supprimer,
            "enable_proxy": reactiver,
            "remove_timeout": supprimer_timeout
        }

        if action not in operations:
            return action

        operations[action]()

        final = lire()

        if not policy.proxy_sain(final):
            raise RuntimeError("Restauration non confirmee")

        return "restored"



import os
import tempfile


def autorisation_active(dossier=WATCHDOG_DIR):
    try:
        (Path(dossier) / MANIFEST_NAME).lstat()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return True


def armer_secours(
    identifiant,
    dossier=WATCHDOG_DIR,
    lire=lire_proxy,
    horloge=time.time,
    *,
    scenario="network_latency"
):
    if not isinstance(scenario, str) or scenario not in policy.SCENARIOS:
        raise ValueError("Scenario non autorise")

    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)

    with verrou_docker(dossier / LOCK_NAME):

        if autorisation_active(dossier):
            raise RuntimeError("Autorisation deja active")

        proxy = lire()

        if not proxy_valide(proxy) or proxy["toxics"]:
            raise RuntimeError("Proxy non conforme")

        now = horloge()

        manifest = {
            "experiment_id": identifiant,
            "scenario": scenario,
            "toxic_name": policy.SCENARIOS[scenario]["toxic_name"],
            "injection_intent": True,
            "armed_epoch": now
        }

        if not autorisation_valide(manifest, now):
            raise ValueError("Autorisation invalide")

        chemin = dossier / MANIFEST_NAME
        temporaire = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=dossier,
                delete=False
            ) as fichier:

                temporaire = Path(fichier.name)
                json.dump(manifest, fichier, indent=2)
                fichier.flush()
                os.fsync(fichier.fileno())

            os.replace(temporaire, chemin)

        finally:
            if temporaire is not None:
                temporaire.unlink(missing_ok=True)

        return manifest



def lire_manifest(dossier=WATCHDOG_DIR):

    chemin = Path(dossier) / MANIFEST_NAME

    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def restaurer_latence_autorisee(
    identifiant,
    dossier=WATCHDOG_DIR,
    lire=lire_proxy,
    supprimer=supprimer_latence,
    horloge=time.time
):

    dossier = Path(dossier)

    with verrou_docker(dossier / LOCK_NAME):

        manifest = lire_manifest(dossier)

        if manifest is None:
            return "no_authorization"

        if not autorisation_valide(manifest, horloge()):
            return "refuse"

        if manifest["experiment_id"] != identifiant:
            return "refuse"

        if manifest["scenario"] != "network_latency":
            return "refuse"

        proxy = lire()

        if not proxy_valide(proxy):
            return "refuse"

        if not proxy["toxics"]:
            return "already_restored"

        if proxy["toxics"] != [EXPECTED_TOXIC]:
            return "refuse"

        supprimer()

        final = lire()

        if not proxy_valide(final) or final["toxics"]:
            raise RuntimeError("Restauration non confirmee")

        return "restored"



def restaurer_reseau_autorise(
    identifiant,
    scenario,
    dossier=WATCHDOG_DIR,
    lire=lire_proxy,
    supprimer=supprimer_latence,
    horloge=time.time,
    *,
    reactiver=reactiver_proxy,
    supprimer_timeout=supprimer_timeout_toxic
):

    dossier = Path(dossier)

    with verrou_docker(dossier / LOCK_NAME):

        manifest = lire_manifest(dossier)

        if manifest is None:
            return "no_authorization"

        if not autorisation_valide(manifest, horloge()):
            return "refuse"

        if (
            manifest["experiment_id"] != identifiant
            or manifest["scenario"] != scenario
        ):
            return "refuse"

        action = policy.etat_perturbation(
            manifest, lire(), horloge()
        )

        if action in ("refuse", "already_restored"):
            return action

        operations = {
            "remove_latency": supprimer,
            "enable_proxy": reactiver,
            "remove_timeout": supprimer_timeout
        }

        if action not in operations:
            return "refuse"

        operations[action]()

        if not policy.proxy_sain(lire()):
            raise RuntimeError("Restauration non confirmee")

        return "restored"


def restaurer_depuis_watchdog(scenario, valeur):

    if __package__:
        from .ccc_shutdown_coordination import CoordinationBusy
    else:
        from ccc_shutdown_coordination import CoordinationBusy

    if not valeur:
        raise RuntimeError("Signal READY absent")

    signal = Path(valeur).resolve()

    if (
        signal.parent != WATCHDOG_DIR.resolve()
        or signal.suffix != ".ready"
        or not re.fullmatch(r"[0-9a-f]{32}", signal.stem)
    ):
        raise RuntimeError("Identifiant watchdog invalide")

    limite = time.monotonic() + 10

    while True:

        try:
            resultat = restaurer_reseau_autorise(
                signal.stem, scenario
            )
            break

        except CoordinationBusy:

            if time.monotonic() >= limite:
                raise RuntimeError("Verrou reseau indisponible")

            time.sleep(0.5)

    if resultat not in ("restored", "already_restored"):
        raise RuntimeError(
            "Restauration refusee : " + resultat
        )

    return resultat


def cloturer_secours(
    identifiant,
    dossier=WATCHDOG_DIR,
    lire=lire_proxy,
    horloge=time.time,
    *,
    scenario="network_latency"
):

    dossier = Path(dossier)

    with verrou_docker(dossier / LOCK_NAME):

        manifest = lire_manifest(dossier)

        if manifest is None:
            return "no_authorization"

        now = horloge()

        if not autorisation_valide(manifest, now):
            return "refuse"

        if manifest["experiment_id"] != identifiant:
            return "refuse"

        if manifest["scenario"] != scenario:
            return "refuse"

        proxy = lire()

        action = decider_action(manifest, proxy, now)

        if action == "wait":
            return "wait"

        if action != "already_restored":
            return "refuse"

        archive = dossier / (
            scenario + "_" + identifiant + ".closed.json"
        )

        if archive.exists():
            raise RuntimeError("Archive deja presente")

        (dossier / MANIFEST_NAME).rename(archive)

        return "closed"


def autotest():

    now = time.time()

    manifest = {
        "experiment_id": "a" * 32,
        "scenario": "network_latency",
        "toxic_name": TOXIC_NAME,
        "injection_intent": True,
        "armed_epoch": now - 60
    }

    normal = {
        "name": "oracle-proxy",
        "upstream": "oracle-lab:1521",
        "listen": "[::]:21521",
        "enabled": True,
        "toxics": []
    }

    fault = {
        **normal,
        "toxics": [EXPECTED_TOXIC]
    }

    tests = [
        ("Sans autorisation", None, fault, "idle"),

        ("Avant echeance",
         {**manifest, "armed_epoch": now - 10},
         fault, "wait"),

        ("Latence abandonnee",
         manifest, fault, "remove_latency"),

        ("Proxy deja restaure",
         manifest, normal, "already_restored"),

        ("Mauvaise destination",
         manifest, {**fault, "upstream": "invalid"},
         "refuse"),

        ("Toxic inconnu",
         manifest, {**normal, "toxics": [{"name": "other"}]},
         "refuse"),

        ("Proxy desactive",
         manifest, {**fault, "enabled": False},
         "refuse"),

        ("Autorisation invalide",
         {**manifest, "injection_intent": False},
         fault, "refuse"),

        ("Identifiant invalide",
         {**manifest, "experiment_id": "invalid"},
         fault, "refuse"),

        ("Horodatage futur",
         {**manifest, "armed_epoch": now + 60},
         fault, "refuse")
    ]

    for nom, m, p, attendu in tests:

        resultat = decider_action(m, p, now)

        assert resultat == attendu, (nom, resultat)

        print(nom, ":", resultat, "-> OK")

    print("NETWORK RESCUE SELF-TEST : 10/10 OK")



def journal(message):

    from datetime import datetime, timezone

    WATCHDOG_DIR.mkdir(parents=True, exist_ok=True)

    ligne = (
        datetime.now(timezone.utc).isoformat()
        + " | " + message
    )

    chemin = WATCHDOG_DIR / "network_rescue.log"

    with chemin.open("a", encoding="utf-8") as fichier:
        fichier.write(ligne + "\n")

    print(ligne, flush=True)


def lancer_secours():

    try:
        resultat = executer_secours()

        if resultat == "idle":
            proxy = lire_proxy()

            if not proxy_valide(proxy) or proxy["toxics"]:
                raise RuntimeError(
                    "Proxy non sain sans autorisation"
                )

        journal("NETWORK RESCUE : " + resultat)

        if resultat == "refuse":
            raise RuntimeError("Intervention refusee")

    except Exception as erreur:
        journal("ALERTE : " + type(erreur).__name__)
        raise


def main():

    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)

    modes.add_argument("--self-test", action="store_true")
    modes.add_argument("--check", action="store_true")
    modes.add_argument("--rescue", action="store_true")

    args = parser.parse_args()

    if args.self_test:
        autotest()

    elif args.rescue:
        lancer_secours()

    else:
        proxy = lire_proxy()

        assert proxy_valide(proxy)
        assert not proxy["toxics"]

        print("Identite du proxy : OK")
        print("Perturbations : 0")
        print("Delai de secours :", SECURITY_DELAY, "s")
        print("NETWORK RESCUE CHECK : OK")
        print("Aucune modification effectuee.")


if __name__ == "__main__":
    main()
