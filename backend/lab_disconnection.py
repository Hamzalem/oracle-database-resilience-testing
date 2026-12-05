"""
Chaos Control Center - Network Disconnection.
Coupure du proxy Oracle local, sans ecriture SQL.
Desactive par defaut.
"""

import json
import os
import subprocess
import sys
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import (
    Request as URLRequest,
    ProxyHandler,
    build_opener,
)

from fastapi import APIRouter, HTTPException, Request, Response

from backend import database, lab_latency
from backend.lab_experiment_guard import launch_lock


router = APIRouter(
    prefix="/lab",
    tags=["Chaos Experiments"]
)

ROOT = Path(__file__).resolve().parent.parent
WATCHDOG = ROOT / "scripts" / "ccc_disconnect_watchdog.py"
URGENCE = ROOT / "scripts" / "arret_urgence.ps1"

PROXY_URL = "http://127.0.0.1:8474/proxies/oracle-proxy"

ORIGIN = "http://127.0.0.1:5500"
CONFIRMATION = "START_LOCAL_DISCONNECTION"

DURATION_S = 15
watchdog_process = None

LIVE_DISCONNECTION_ENABLED = False

http = build_opener(ProxyHandler({}))


def autoriser(request):
    adresse = request.client.host if request.client else None

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    if not LIVE_DISCONNECTION_ENABLED:
        raise HTTPException(403, "Network safety validation pending")

    if os.getenv("ENABLE_LOCAL_CHAOS") != "1":
        raise HTTPException(403, "Chaos experiments disabled")

    if os.getenv("ENABLE_LOCAL_DISCONNECTION") != "1":
        raise HTTPException(403, "Disconnection disabled")

    if os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") != "1":
        raise HTTPException(403, "Emergency stop disabled")

    if os.getenv("DB_USER") != "LOGISTIQUE_LOAD_TEST":
        raise HTTPException(403, "Invalid Oracle schema")

    if os.getenv("DB_DSN") != "127.0.0.1:21521/FREEPDB1":
        raise HTTPException(403, "Invalid Oracle endpoint")

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("x-lab-confirm") != CONFIRMATION:
        raise HTTPException(403, "Confirmation required")


def lire_proxy():
    with http.open(PROXY_URL, timeout=5) as reponse:
        return json.load(reponse)


def verifier_proxy_initial():
    try:
        proxy = lire_proxy()
    except Exception:
        raise HTTPException(503, "Toxiproxy unavailable")

    if (
        proxy.get("name") != "oracle-proxy"
        or proxy.get("upstream") != "oracle-lab:1521"
        or proxy.get("enabled") is not True
        or not isinstance(proxy.get("toxics"), list)
    ):
        raise HTTPException(503, "Invalid proxy configuration")

    if proxy["toxics"]:
        raise HTTPException(409, "Another network fault is active")


def verifier_oracle():
    if database.pool is None:
        raise HTTPException(503, "Oracle pool unavailable")

    try:
        with database.pool.acquire() as connexion:
            connexion.call_timeout = 3000

            with connexion.cursor() as curseur:
                curseur.execute("SELECT USER FROM DUAL")
                utilisateur = curseur.fetchone()[0]

        if utilisateur != "LOGISTIQUE_LOAD_TEST":
            raise HTTPException(403, "Unexpected Oracle user")

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(503, "Oracle check failed")


def verifier_experiences():
    global watchdog_process

    # Le verrou partage protege les lancements concurrents.
    # Ce controle verifie aussi les processus encore actifs.
    from backend import lab_timeout

    processus_timeout = lab_timeout.watchdog_process

    if (
        processus_timeout is not None
        and processus_timeout.poll() is None
    ):
        raise HTTPException(
            409, "Connection Timeout still active"
        )

    processus_latence = lab_latency.watchdog_process

    if (
        processus_latence is not None
        and processus_latence.poll() is None
    ):
        raise HTTPException(409, "Network Latency still active")

    if (
        watchdog_process is not None
        and watchdog_process.poll() is None
    ):
        raise HTTPException(409, "Disconnection already active")


def demarrer_watchdog(identifiant):
    dossier = ROOT / "results" / "watchdog"
    dossier.mkdir(parents=True, exist_ok=True)

    signal = (dossier / f"{identifiant}.ready").resolve()
    journal = dossier / f"{identifiant}.log"

    environnement = os.environ.copy()
    environnement["CCC_DISCONNECT_WATCHDOG_ARMED"] = "1"
    environnement["CCC_DISCONNECT_READY_FILE"] = str(signal)

    flags = (
        getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "DETACHED_PROCESS", 0)
    )

    with journal.open("x", encoding="utf-8") as sortie:
        processus = subprocess.Popen(
            [
                str(Path(sys._base_executable).resolve(strict=True)),
                "-u",
                str(WATCHDOG),
                "--watch"
            ],
            cwd=str(ROOT),
            env=environnement,
            stdin=subprocess.DEVNULL,
            stdout=sortie,
            stderr=subprocess.STDOUT,
            creationflags=flags,
            close_fds=True,
            shell=False
        )

    limite = time.monotonic() + 12

    while time.monotonic() < limite:
        if processus.poll() is not None:
            break

        if signal.is_file():
            if signal.read_text(
                encoding="utf-8"
            ).strip() == "READY":
                return processus, journal

        time.sleep(0.1)

    if processus.poll() is None:
        processus.terminate()

    raise RuntimeError("Disconnect watchdog not ready")


def couper_proxy():
    requete = URLRequest(
        PROXY_URL,
        data=json.dumps({
            "enabled": False
        }).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with http.open(requete, timeout=5) as reponse:
        if reponse.status != 200:
            raise RuntimeError("Proxy interruption rejected")

    proxy = lire_proxy()

    if (
        proxy.get("name") != "oracle-proxy"
        or proxy.get("enabled") is not False
        or proxy.get("upstream") != "oracle-lab:1521"
        or proxy.get("toxics") != []
    ):
        raise RuntimeError("Proxy disconnection not confirmed")


def restauration_secours():
    if not URGENCE.is_file():
        return False

    try:
        resultat = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(URGENCE)
            ],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            errors="replace",
            timeout=50,
            shell=False
        )

        proxy = lire_proxy()

        return (
            resultat.returncode == 0
            and proxy.get("name") == "oracle-proxy"
            and proxy.get("upstream") == "oracle-lab:1521"
            and proxy.get("enabled") is True
            and proxy.get("toxics") == []
        )

    except Exception:
        return False


@router.options(
    "/disconnection/start",
    include_in_schema=False
)
def preflight_disconnection(request: Request):
    adresse = request.client.host if request.client else None

    if (
        adresse not in ("127.0.0.1", "::1")
        or request.headers.get("origin") != ORIGIN
        or request.headers.get(
            "access-control-request-method"
        ) != "POST"
    ):
        raise HTTPException(403, "Preflight denied")

    entetes = {
        valeur.strip().lower()
        for valeur in request.headers.get(
            "access-control-request-headers", ""
        ).split(",")
        if valeur.strip()
    }

    if not entetes.issubset(
        {"x-lab-confirm", "content-type"}
    ):
        raise HTTPException(403, "Headers denied")

    return Response(
        status_code=204,
        headers={
            "Access-Control-Allow-Origin": ORIGIN,
            "Access-Control-Allow-Methods": "POST",
            "Access-Control-Allow-Headers":
                "X-Lab-Confirm, Content-Type",
            "Vary": "Origin"
        }
    )


@router.post("/disconnection/start")
def lancer_disconnection(
    request: Request,
    response: Response
):
    global watchdog_process

    autoriser(request)

    from backend import lab_safety
    from backend import lab_network_protection as protection
    from backend.lab_experiment_guard import shutdown_cancel_token

    token = shutdown_cancel_token()
    operation_acquise = False

    if not launch_lock.acquire(blocking=False):
        raise HTTPException(409, "Experiment launch in progress")

    try:

        operation_acquise = lab_safety.operation_lock.acquire(
            blocking=False
        )

        if not operation_acquise:
            raise HTTPException(409, "Emergency Stop active")

        from backend import lab_pool_safety
        from backend.lab_experiment_guard import shutdown_active, network_recovery_pending

        if network_recovery_pending():
            raise HTTPException(409, "Network recovery pending")

        if shutdown_active():
            raise HTTPException(
                409,
                "Oracle Shutdown or recovery still active"
            )

        if lab_pool_safety.experience_active():
            raise HTTPException(
                409,
                "Connection Pool Saturation still active"
            )

        verifier_experiences()
        verifier_proxy_initial()
        verifier_oracle()

        if not WATCHDOG.is_file() or not URGENCE.is_file():
            raise HTTPException(503, "Safety scripts missing")

        try:
            lab_latency.verifier_secours_windows()
        except Exception:
            raise HTTPException(503, "Network rescue preflight failed")

        identifiant = uuid.uuid4().hex
        deadline = time.monotonic() + 7

        try:
            watchdog_process, journal = demarrer_watchdog(
                identifiant
            )
        except Exception:
            raise HTTPException(
                503,
                "Disconnect watchdog failed to start"
            )

        try:

            protection.injecter_protege(
                identifiant,
                "network_disconnection",
                watchdog_process,
                token,
                couper_proxy,
                deadline
            )

        except Exception:

            restaure = protection.restauration_secours(
                identifiant,
                "network_disconnection"
            )

            raise HTTPException(
                503,
                "Injection not safely confirmed. "
                + (
                    "Recovery verified."
                    if restaure
                    else "Recovery pending; verify Toxiproxy."
                )
            )

        dossier = ROOT / "results" / "experiments"
        dossier.mkdir(parents=True, exist_ok=True)

        resultat = {
            "experiment_id": identifiant,
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "scenario": "network_disconnection",
            "maximum_duration_s": DURATION_S,
            "schema": "LOGISTIQUE_LOAD_TEST",
            "status": "started",
            "watchdog_log": str(journal.relative_to(ROOT))
        }

        try:
            chemin = dossier / (
                f"disconnection_{identifiant}.json"
            )

            with chemin.open(
                "x", encoding="utf-8"
            ) as fichier:
                json.dump(resultat, fichier, indent=2)

        except OSError:
            resultat["record_warning"] = "Metadata not saved"

        response.headers["Access-Control-Allow-Origin"] = ORIGIN
        response.headers["Vary"] = "Origin"

        return resultat

    finally:

        if operation_acquise:
            lab_safety.operation_lock.release()

        launch_lock.release()


@router.post("/disconnection/close/{experiment_id}")
def fermer_disconnection(
    experiment_id: str,
    request: Request
):

    from backend import lab_network_protection as protection

    protection.autoriser_cloture(
        request,
        "CLOSE_LOCAL_DISCONNECTION"
    )

    return protection.cloturer_experience(
        experiment_id,
        "network_disconnection"
    )
