import json
import time
import uuid
import math
import statistics
import re
import subprocess

from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, ProxyHandler, build_opener
from urllib.error import HTTPError, URLError

from scripts import ccc_network_rescue as r
from scripts import ccc_network_policy as policy

BASE = "http://127.0.0.1:8001"
ORIGIN = "http://127.0.0.1:5500"
SCENARIO = "connection_timeout"

REPETITIONS = 5
CONCURRENCY = 3

SERIES_ID = uuid.uuid4().hex

DOSSIER = (
    Path("results/comparison/complementary/connection_timeout")
    / SERIES_ID
)


def utc():
    return datetime.now(timezone.utc).isoformat()


def client():
    return build_opener(ProxyHandler({}))


def appeler(path, method="GET", confirmation=None):

    headers = {"Origin": ORIGIN}

    if confirmation:
        headers["X-Lab-Confirm"] = confirmation

    req = Request(
        BASE + path,
        method=method,
        headers=headers
    )

    try:
        with client().open(req, timeout=60) as response:
            return json.load(response)

    except HTTPError as erreur:

        try:
            contenu = json.loads(
                erreur.read(4096).decode("utf-8")
            )
            detail = contenu.get("detail", "Unavailable")

        except Exception:
            detail = "Response detail unavailable"

        erreur.lab_detail = str(detail)[:500]

        print(
            "API ERROR:", erreur.code,
            "| Path:", path,
            "| Detail:", erreur.lab_detail,
            flush=True
        )

        raise



def attendre_fenetre_secours():

    limite = time.monotonic() + 90

    commande = (
        "$t=Get-ScheduledTask "
        "-TaskName CCC-Network-Rescue; "
        "$i=Get-ScheduledTaskInfo "
        "-TaskName CCC-Network-Rescue; "
        "[pscustomobject]@{"
        "state=$t.State.ToString();"
        "enabled=$t.Settings.Enabled;"
        "last_result=$i.LastTaskResult;"
        "age=([datetime]::Now-$i.LastRunTime).TotalSeconds;"
        "next_s=($i.NextRunTime-[datetime]::Now).TotalSeconds"
        "}|ConvertTo-Json -Compress"
    )

    while time.monotonic() < limite:

        resultat = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command", commande
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
            creationflags=subprocess.CREATE_NO_WINDOW
        )

        info = json.loads(resultat.stdout)

        print(
            "Rescue:", info["state"],
            "| Last result:", info["last_result"],
            "| Next run:", round(info["next_s"], 1),
            "s",
            flush=True
        )

        if (
            info["state"] == "Ready"
            and info["enabled"] is True
            and info["last_result"] == 0
            and 0 <= info["age"] <= 180
            and 25 <= info["next_s"] <= 120
        ):

            print("Rescue launch window : OK")
            return

        time.sleep(2)

    raise RuntimeError(
        "Suitable rescue window unavailable"
    )


def verifier_securite():

    health = appeler("/lab/health")
    controls = appeler("/lab/experiment-controls")
    pool = appeler("/lab/pool/status")

    assert health["lab_status"] == "healthy"
    assert health["active_faults"] == 0

    assert controls["experiment_active"] is False
    assert controls["emergency_stop_enabled"] is True
    assert controls["network_timeout_enabled"] is True
    assert controls["network_manifest_pending"] is False
    assert controls["network_recovery_required"] is False

    for k in (
        "network_latency_enabled",
        "network_disconnection_enabled",
        "connection_pool_saturation_enabled",
        "oracle_shutdown_enabled"
    ):
        assert controls[k] is False

    assert pool["pool_busy"] == 0
    assert pool["pool_max"] == 5

    assert policy.proxy_sain(r.lire_proxy())

    assert not r.autorisation_active()

    for nom in (
        "oracle_shutdown.active",
        "oracle_shutdown.rescue.json",
        "network_latency.rescue.json"
    ):

        assert not (
            Path("results/watchdog") / nom
        ).exists(), nom

    return health


def etat_proxy():

    proxy = r.lire_proxy()

    if policy.proxy_sain(proxy):
        return "healthy"

    if (
        policy.identite_proxy_valide(proxy)
        and proxy["enabled"] is True
        and proxy["toxics"] == [
            policy.SCENARIOS[SCENARIO]["expected_toxic"]
        ]
    ):
        return "timeout"

    return "unexpected"


def mesurer(phase):

    timestamp = utc()
    debut = time.monotonic()

    statut = None
    erreur = None

    try:

        with client().open(
            BASE + "/inventory",
            timeout=20
        ) as response:

            response.read()
            statut = response.status

    except HTTPError as e:

        statut = e.code
        e.close()

    except (URLError, TimeoutError, OSError) as e:

        erreur = type(e).__name__

    fin = time.monotonic()

    return {
        "phase": phase,
        "timestamp_utc": timestamp,
        "finished_at_utc": utc(),
        "started_monotonic": debut,
        "finished_monotonic": fin,
        "status": statut,
        "transport_error": erreur,
        "response_time_ms": round(
            (fin - debut) * 1000, 3
        )
    }


def afficher(m):

    print(
        m["phase"].upper(),
        "| HTTP", m["status"],
        "|", m["response_time_ms"], "ms",
        flush=True
    )


def charge_normale(phase, observations):

    limite = time.monotonic() + 30

    with ThreadPoolExecutor(
        max_workers=CONCURRENCY
    ) as executor:

        while time.monotonic() < limite:

            assert etat_proxy() == "healthy"

            futures = [
                executor.submit(mesurer, phase)
                for _ in range(CONCURRENCY)
            ]

            mesures = [f.result() for f in futures]

            observations.extend(mesures)

            for m in mesures:

                afficher(m)

            assert all(
                m["status"] == 200
                and m["transport_error"] is None
                for m in mesures
            )

            time.sleep(1)


def statistiques(observations):

    n = len(observations)

    if not n:
        return {"requests": 0}

    valeurs = sorted(
        m["response_time_ms"] for m in observations
    )

    return {
        "requests": n,

        "http_200": sum(
            m["status"] == 200 for m in observations
        ),

        "http_503": sum(
            m["status"] == 503 for m in observations
        ),

        "transport_errors": sum(
            m["transport_error"] is not None
            for m in observations
        ),

        "mean_ms": round(statistics.mean(valeurs), 3),

        "median_ms": round(
            statistics.median(valeurs), 3
        ),

        "p95_ms": valeurs[
            math.ceil(n * 0.95) - 1
        ],

        "max_ms": max(valeurs)
    }


def repetition(numero):

    observations = []
    etats = []

    rapport = {
        "series_id": SERIES_ID,
        "repetition": numero,
        "scenario": SCENARIO,
        "timestamp_utc": utc(),
        "status": "incomplete",
        "observations": observations,
        "proxy_samples": etats,
        "concurrent_probes": CONCURRENCY
    }

    fichier = DOSSIER / f"run_{numero:02d}.json"

    def echantillon():

        debut = time.monotonic()

        etat = etat_proxy()

        sample = {
            "started_monotonic": debut,
            "finished_monotonic": time.monotonic(),
            "timestamp_utc": utc(),
            "state": etat
        }

        etats.append(sample)

        assert etat != "unexpected"

        return sample

    try:

        print(
            f"\n=== TIMEOUT RUN {numero}/{REPETITIONS} ===",
            flush=True
        )

        verifier_securite()

        # 1. Baseline

        charge_normale("baseline", observations)

        verifier_securite()

        # 2. One controlled fault

        attendre_fenetre_secours()
        verifier_securite()

        lancement = appeler(
            "/lab/timeout/start",
            "POST",
            "START_LOCAL_TIMEOUT"
        )

        rapport["launch_response"] = lancement

        identifiant = lancement["experiment_id"]

        assert re.fullmatch(
            r"[0-9a-f]{32}", identifiant
        )

        assert lancement["status"] == "started"
        assert lancement["scenario"] == SCENARIO
        assert lancement["maximum_duration_s"] == 15

        rapport["experiment_id"] = identifiant

        manifest = r.lire_manifest()

        assert policy.autorisation_valide(
            manifest, time.time()
        )

        assert manifest["experiment_id"] == identifiant
        assert manifest["scenario"] == SCENARIO

        rapport["recovery_manifest"] = manifest

        premier = echantillon()

        assert premier["state"] == "timeout"

        print("Timeout injection : CONFIRMED")

        # 3. Three concurrent read-only probes

        with ThreadPoolExecutor(
            max_workers=CONCURRENCY
        ) as executor:

            futures = [
                executor.submit(mesurer, "pending")
                for _ in range(CONCURRENCY)
            ]

            limite = time.monotonic() + 35

            while True:

                sample = echantillon()

                termines = all(
                    f.done() for f in futures
                )

                if (
                    termines
                    and sample["state"] == "healthy"
                ):
                    break

                if time.monotonic() >= limite:

                    raise RuntimeError(
                        "Automatic restoration not observed"
                    )

                time.sleep(0.25)

            mesures = [f.result() for f in futures]

            observations.extend(mesures)

        # 4. Classify exposure using sampled states

        for m in mesures:

            avant = [
                s for s in etats
                if s["finished_monotonic"]
                <= m["started_monotonic"]
            ]

            apres = [
                s for s in etats
                if s["started_monotonic"]
                >= m["finished_monotonic"]
            ]

            if not apres:
                echantillon()

                apres = [
                    s for s in etats
                    if s["started_monotonic"]
                    >= m["finished_monotonic"]
                ]

            confirme = False

            if avant and apres:

                debut = avant[-1]["started_monotonic"]
                fin = apres[0]["finished_monotonic"]

                couverture = [
                    s for s in etats
                    if debut <= s["started_monotonic"]
                    <= fin
                ]

                confirme = (
                    avant[-1]["state"] == "timeout"
                    and apres[0]["state"] == "timeout"
                    and all(
                        s["state"] == "timeout"
                        for s in couverture
                    )
                )

            m["phase"] = (
                "injection"
                if confirme
                else "transition"
            )

            afficher(m)

        # 5. Watchdog restoration evidence

        journal = (
            Path("results/watchdog")
            / f"{identifiant}.log"
        )

        limite = time.monotonic() + 20

        while time.monotonic() < limite:

            controls = appeler(
                "/lab/experiment-controls"
            )

            if (
                controls["network_recovery_state"]
                == "idle"
                and etat_proxy() == "healthy"
            ):
                break

            time.sleep(0.5)

        else:
            raise RuntimeError("Watchdog still active")

        contenu = journal.read_text(
            encoding="utf-8",
            errors="replace"
        )

        rapport["watchdog_log"] = contenu

        assert (
            "TIMEOUT_WATCHDOG_READY" in contenu
        )

        assert (
            "TIMEOUT_WATCHDOG : timeout detecte."
            in contenu
        )

        assert (
            "WATCHDOG : restauration confirmee."
            in contenu
        )

        assert "Resultat : restored" in contenu

        print("Automatic watchdog restoration : OK")

        # 6. Wait for authorized manifest closure

        limite = time.monotonic() + 65

        while (
            time.time() - manifest["armed_epoch"]
            < policy.SECURITY_DELAY + 1
        ):

            assert etat_proxy() == "healthy"

            if time.monotonic() >= limite:
                raise RuntimeError("Closure delay exceeded")

            time.sleep(0.5)

        cloture = appeler(
            f"/lab/timeout/close/{identifiant}",
            "POST",
            "CLOSE_LOCAL_TIMEOUT"
        )

        rapport["closure"] = cloture

        assert cloture["status"] == "closed"
        assert cloture["manifest_archived"] is True
        assert cloture["oracle_health"] == "healthy"

        verifier_securite()

        print("Recovery manifest : CLOSED")

        # 7. Recovery workload

        charge_normale("recovery", observations)

        rapport["final_health"] = verifier_securite()

        assert len(mesures) == CONCURRENCY

        assert any(
            m["status"] == 503 for m in mesures
        ), "Expected HTTP failure not observed"

        assert all(
            m["status"] in (200, 503)
            and m["transport_error"] is None
            for m in mesures
        )

        rapport["status"] = "validated"

    except BaseException as erreur:

        rapport["error_type"] = type(erreur).__name__

        if isinstance(erreur, HTTPError):

            rapport["http_error_status"] = erreur.code

            rapport["http_error_detail"] = getattr(
                erreur,
                "lab_detail",
                "Unavailable"
            )

        raise

    finally:

        rapport["summary"] = {
            phase: statistiques([
                m for m in observations
                if m["phase"] == phase
            ])
            for phase in (
                "baseline",
                "injection",
                "transition",
                "recovery",
                "pending"
            )
        }

        rapport["finished_at_utc"] = utc()

        with fichier.open("x", encoding="utf-8") as f:

            json.dump(
                rapport,
                f,
                indent=2,
                allow_nan=False
            )

        print("\n=== RUN SUMMARY ===")
        print(json.dumps(rapport["summary"], indent=2))
        print("Report :", fichier)
        print("Status :", rapport["status"])

    return rapport


def main():

    protocole = json.loads(
        Path(
            "results/comparison/"
            "complementary_experiment_protocol.json"
        ).read_text(encoding="utf-8-sig")
    )

    assert protocole["workload"]["concurrent_requests"] == 3

    config = next(
        s for s in protocole["scenarios"]
        if s["scenario"] == SCENARIO
    )

    assert config["repetitions"] == REPETITIONS
    assert config["nominal_fault_seconds"] == 15

    verifier_securite()

    DOSSIER.mkdir(parents=True, exist_ok=False)

    rapports = []

    for numero in range(1, REPETITIONS + 1):

        rapports.append(repetition(numero))

        print(f"REPETITION {numero}/5 : PASSED")

    toutes = [
        m for rapport in rapports
        for m in rapport["observations"]
    ]

    probes = [
        m for m in toutes
        if m["phase"] in ("injection", "transition")
    ]

    assert len(probes) == 15

    bilan = {
        "series_id": SERIES_ID,
        "scenario": SCENARIO,
        "status": "validated",
        "completed_repetitions": len(rapports),
        "requests": len(toutes),
        "fault_probe_requests": len(probes),
        "run_files": [
            f"run_{i:02d}.json"
            for i in range(1, REPETITIONS + 1)
        ],
        "summary": {
            phase: statistiques([
                m for m in toutes
                if m["phase"] == phase
            ])
            for phase in (
                "baseline",
                "injection",
                "transition",
                "recovery"
            )
        }
    }

    bilan["final_health"] = verifier_securite()

    fichier = DOSSIER / "series_summary.json"

    with fichier.open("x", encoding="utf-8") as f:

        json.dump(
            bilan,
            f,
            indent=2,
            allow_nan=False
        )

    print("\n=== COMPLEMENTARY TIMEOUT SERIES ===")
    print(json.dumps(bilan, indent=2))

    print("Series directory :", DOSSIER)

    print("\nTIMEOUT COMPLEMENTARY SERIES : PASSED")


if __name__ == "__main__":
    main()
