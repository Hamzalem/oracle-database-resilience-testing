"""
Chaos Control Center - Controlled Network Latency.
Local laboratory only. Disabled by default.
"""

import json
import os
import subprocess
import sys
import threading
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request as URLRequest
from urllib.request import ProxyHandler, build_opener

from fastapi import APIRouter, HTTPException, Request, Response
from backend import database


router = APIRouter(prefix="/lab", tags=["Chaos Experiments"])

ROOT = Path(__file__).resolve().parent.parent
WATCHDOG = ROOT / "scripts" / "ccc_latency_watchdog.py"
EMERGENCY = ROOT / "scripts" / "arret_urgence.ps1"

PROXY_URL = "http://127.0.0.1:8474/proxies/oracle-proxy"
TOXIC_NAME = "ccc_network_latency_150ms"

ORIGIN = "http://127.0.0.1:5500"
CONFIRMATION = "START_LOCAL_LATENCY"

LATENCY_MS = 150
MAX_DURATION = 30

LIVE_NETWORK_LATENCY_ENABLED = False

from backend.lab_experiment_guard import launch_lock as lock
watchdog_process = None

http = build_opener(ProxyHandler({}))


def verifier_autorisation(request):
    adresse = request.client.host if request.client else None

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    if not LIVE_NETWORK_LATENCY_ENABLED:
        raise HTTPException(403, "Network safety validation pending")

    if os.getenv("ENABLE_LOCAL_CHAOS") != "1":
        raise HTTPException(403, "Chaos experiments disabled")

    if os.getenv("ENABLE_LOCAL_LATENCY") != "1":
        raise HTTPException(403, "Network Latency disabled")

    if os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") != "1":
        raise HTTPException(403, "Emergency stop not enabled")

    if os.getenv("DB_USER") != "LOGISTIQUE_LOAD_TEST":
        raise HTTPException(403, "Invalid database schema")

    if os.getenv("DB_DSN") != "127.0.0.1:21521/FREEPDB1":
        raise HTTPException(403, "Invalid Oracle endpoint")

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("x-lab-confirm") != CONFIRMATION:
        raise HTTPException(403, "Confirmation required")


def lire_proxy():
    with http.open(PROXY_URL, timeout=5) as reponse:
        return json.load(reponse)


def verifier_proxy_libre():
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
        raise HTTPException(503, "Unexpected proxy configuration")

    if proxy["toxics"]:
        raise HTTPException(409, "Network fault already active")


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
        raise HTTPException(503, "Oracle health check failed")



def verifier_secours_windows():

    pythonw = Path(
        sys._base_executable
    ).resolve(strict=True).with_name("pythonw.exe")

    script = ROOT / "scripts" / "ccc_network_check_rescue.ps1"

    if not pythonw.is_file() or not script.is_file():
        raise RuntimeError("Network rescue protection missing")

    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy", "Bypass",
            "-File", str(script),
            "-Pythonw", str(pythonw)
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
        shell=False
    )


def demarrer_watchdog(identifiant):
    dossier = ROOT / "results" / "watchdog"
    dossier.mkdir(parents=True, exist_ok=True)

    signal = (dossier / f"{identifiant}.ready").resolve()
    journal = dossier / f"{identifiant}.log"

    environnement = os.environ.copy()
    environnement["CCC_WATCHDOG_ARMED"] = "1"
    environnement["CCC_WATCHDOG_READY_FILE"] = str(signal)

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
            close_fds=True
        )

    limite = time.monotonic() + 7

    while time.monotonic() < limite:
        if processus.poll() is not None:
            break

        if signal.is_file():
            if signal.read_text(encoding="utf-8").strip() == "READY":
                return processus, journal

        time.sleep(0.1)

    if processus.poll() is None:
        processus.terminate()

    raise RuntimeError("Watchdog did not confirm READY")


def injecter_latence():
    configuration = {
        "name": TOXIC_NAME,
        "type": "latency",
        "stream": "downstream",
        "toxicity": 1.0,
        "attributes": {
            "latency": LATENCY_MS,
            "jitter": 0
        }
    }

    requete = URLRequest(
        PROXY_URL + "/toxics",
        data=json.dumps(configuration).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with http.open(requete, timeout=8) as reponse:
        if reponse.status not in (200, 201):
            raise RuntimeError("Injection not confirmed")

    proxy = lire_proxy()
    toxics = proxy.get("toxics", [])

    if (
        proxy.get("enabled") is not True
        or len(toxics) != 1
        or toxics[0].get("name") != TOXIC_NAME
    ):
        raise RuntimeError("Unexpected fault state")


def restauration_secours():
    try:
        subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(EMERGENCY)
            ],
            cwd=str(ROOT),
            timeout=45,
            capture_output=True,
            check=False
        )
    except Exception:
        pass



def injecter_latence_protegee(identifiant, processus, token):

    from scripts import ccc_network_rescue as r
    from backend.lab_experiment_guard import shutdown_cancel_token

    if shutdown_cancel_token() != token:
        raise RuntimeError("Emergency cancellation requested")

    if processus.poll() is not None:
        raise RuntimeError("Watchdog inactive")

    r.armer_secours(identifiant)

    with r.verrou_docker(r.WATCHDOG_DIR / r.LOCK_NAME):

        manifest = r.lire_manifest()
        now = time.time()

        if not r.autorisation_valide(manifest, now):
            raise RuntimeError("Invalid recovery authorization")

        if manifest["experiment_id"] != identifiant:
            raise RuntimeError("Wrong experiment identity")

        if now - manifest["armed_epoch"] > 10:
            raise RuntimeError("Injection authorization expired")

        if processus.poll() is not None:
            raise RuntimeError("Watchdog inactive")

        if shutdown_cancel_token() != token:
            raise RuntimeError("Emergency cancellation requested")

        verifier_proxy_libre()

        if processus.poll() is not None:
            raise RuntimeError("Watchdog inactive")

        if shutdown_cancel_token() != token:
            raise RuntimeError("Emergency cancellation requested")

        injecter_latence()

        if shutdown_cancel_token() != token:
            raise RuntimeError("Emergency cancellation requested")


@router.options("/latency/start", include_in_schema=False)
def options_latency(request: Request, response: Response):
    adresse = request.client.host if request.client else None

    if (
        adresse not in ("127.0.0.1", "::1")
        or request.headers.get("origin") != ORIGIN
        or request.headers.get("access-control-request-method") != "POST"
    ):
        raise HTTPException(403, "Preflight not authorized")

    entetes = {
        valeur.strip().lower()
        for valeur in request.headers.get(
            "access-control-request-headers", ""
        ).split(",")
        if valeur.strip()
    }

    if not entetes.issubset({"x-lab-confirm", "content-type"}):
        raise HTTPException(403, "Headers not authorized")

    response.headers["Access-Control-Allow-Origin"] = ORIGIN
    response.headers["Access-Control-Allow-Methods"] = "POST"
    response.headers["Access-Control-Allow-Headers"] = (
        "X-Lab-Confirm, Content-Type"
    )
    response.headers["Vary"] = "Origin"
    response.status_code = 204


@router.post("/latency/start")
def lancer_latency(request: Request, response: Response):
    global watchdog_process

    verifier_autorisation(request)

    from backend import lab_safety
    from backend.lab_experiment_guard import shutdown_cancel_token

    token = shutdown_cancel_token()
    operation_acquise = False

    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Experiment operation in progress")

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

        if (
            watchdog_process is not None
            and watchdog_process.poll() is None
        ):
            raise HTTPException(409, "Watchdog already running")

        from backend import lab_disconnection

        processus = lab_disconnection.watchdog_process
        if processus is not None and processus.poll() is None:
            raise HTTPException(
                409, 'Network Disconnection still active'
            )

        from backend import lab_timeout

        processus_timeout = lab_timeout.watchdog_process

        if (
            processus_timeout is not None
            and processus_timeout.poll() is None
        ):
            raise HTTPException(
                409, "Connection Timeout still active"
            )

        verifier_proxy_libre()
        verifier_oracle()

        if not WATCHDOG.is_file() or not EMERGENCY.is_file():
            raise HTTPException(503, "Safety scripts missing")

        try:
            verifier_secours_windows()
        except Exception:
            raise HTTPException(503, "Network rescue preflight failed")

        identifiant = uuid.uuid4().hex

        try:
            watchdog_process, journal = demarrer_watchdog(
                identifiant
            )
        except Exception:
            raise HTTPException(503, "Watchdog startup failed")

        try:
            injecter_latence_protegee(
                identifiant, watchdog_process, token
            )

        except Exception:
            from scripts import ccc_network_rescue as r

            try:
                resultat = r.restaurer_latence_autorisee(
                    identifiant
                )
                print("Network fallback :", resultat, flush=True)

            except Exception:
                print(
                    "Network fallback pending; rescue required",
                    flush=True
                )
            raise HTTPException(
                503,
                "Injection not confirmed; recovery attempted. "
                "Verify Toxiproxy before retrying."
            )

        dossier = ROOT / "results" / "experiments"
        dossier.mkdir(parents=True, exist_ok=True)

        rapport = {
            "experiment_id": identifiant,
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "scenario": "network_latency",
            "latency_ms": LATENCY_MS,
            "maximum_duration_s": MAX_DURATION,
            "schema": "LOGISTIQUE_LOAD_TEST",
            "status": "started",
            "watchdog_log": str(journal.relative_to(ROOT))
        }

        try:
            with (dossier / f"latency_{identifiant}.json").open(
                "x", encoding="utf-8"
            ) as fichier:
                json.dump(rapport, fichier, indent=2)
        except OSError:
            # L'experience reste protegee par le watchdog.
            rapport["record_warning"] = "Metadata not saved"

        response.headers["Access-Control-Allow-Origin"] = ORIGIN
        response.headers["Vary"] = "Origin"

        return rapport

    finally:
        if operation_acquise:
            lab_safety.operation_lock.release()

        lock.release()


def cloturer_experience_latence(identifiant):

    import re

    from backend import lab_safety
    from scripts import ccc_network_rescue as r

    if not re.fullmatch(r"[0-9a-f]{32}", identifiant):
        raise HTTPException(400, "Invalid experiment ID")

    if not lock.acquire(blocking=False):
        raise HTTPException(409, "Experiment operation in progress")

    operation_acquise = False

    try:

        operation_acquise = lab_safety.operation_lock.acquire(
            blocking=False
        )

        if not operation_acquise:
            raise HTTPException(409, "Emergency Stop active")

        if (
            watchdog_process is not None
            and watchdog_process.poll() is None
        ):
            raise HTTPException(409, "Watchdog still active")

        verifier_oracle()

        try:
            resultat = r.cloturer_secours(identifiant)

        except Exception:
            raise HTTPException(503, "Closure not confirmed")

        if resultat == "wait":
            raise HTTPException(409, "Recovery delay not elapsed")

        if resultat == "no_authorization":
            raise HTTPException(404, "No active recovery manifest")

        if resultat != "closed":
            raise HTTPException(409, "Closure refused")

        return {
            "experiment_id": identifiant,
            "scenario": "network_latency",
            "status": "closed",
            "manifest_archived": True,
            "proxy_restored": True,
            "oracle_health": "healthy"
        }

    finally:

        if operation_acquise:
            lab_safety.operation_lock.release()

        lock.release()


@router.post("/latency/close/{experiment_id}")
def fermer_latence(
    experiment_id: str,
    request: Request
):

    adresse = request.client.host if request.client else None

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("x-lab-confirm") != "CLOSE_LOCAL_LATENCY":
        raise HTTPException(403, "Confirmation required")

    return cloturer_experience_latence(experiment_id)
