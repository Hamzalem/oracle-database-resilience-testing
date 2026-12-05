"""Chaos Control Center - Connection Timeout, local laboratory only."""

import json
import os
import subprocess
import sys
import time
import uuid

from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request as URLRequest
from urllib.request import ProxyHandler, build_opener

from fastapi import APIRouter, HTTPException, Request, Response
from backend import lab_latency, lab_disconnection
from backend.lab_experiment_guard import launch_lock

router = APIRouter(prefix="/lab", tags=["Chaos Experiments"])

ROOT = Path(__file__).resolve().parent.parent
WATCHDOG = ROOT / "scripts" / "ccc_timeout_watchdog.py"
URGENCE = ROOT / "scripts" / "arret_urgence.ps1"

URL = "http://127.0.0.1:8474/proxies/oracle-proxy"
ORIGIN = "http://127.0.0.1:5500"
TOXIC = "ccc_connection_timeout"

http = build_opener(ProxyHandler({}))
watchdog_process = None

LIVE_TIMEOUT_ENABLED = False


def autoriser(request):
    adresse = request.client.host if request.client else None

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    if not LIVE_TIMEOUT_ENABLED:
        raise HTTPException(403, "Network safety validation pending")

    if os.getenv("ENABLE_LOCAL_CHAOS") != "1":
        raise HTTPException(403, "Chaos experiments disabled")

    if os.getenv("ENABLE_LOCAL_TIMEOUT") != "1":
        raise HTTPException(403, "Connection Timeout disabled")

    if os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") != "1":
        raise HTTPException(403, "Emergency Stop disabled")

    if (
        os.getenv("DB_USER") != "LOGISTIQUE_LOAD_TEST"
        or os.getenv("DB_DSN") != "127.0.0.1:21521/FREEPDB1"
    ):
        raise HTTPException(403, "Invalid Oracle configuration")

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("x-lab-confirm") != "START_LOCAL_TIMEOUT":
        raise HTTPException(403, "Confirmation required")


def lire_proxy():
    with http.open(URL, timeout=5) as r:
        return json.load(r)


def verifier_proxy():
    try:
        p = lire_proxy()
    except Exception:
        raise HTTPException(503, "Toxiproxy unavailable")

    if (
        p.get("name") != "oracle-proxy"
        or p.get("upstream") != "oracle-lab:1521"
        or p.get("enabled") is not True
        or not isinstance(p.get("toxics"), list)
    ):
        raise HTTPException(503, "Invalid proxy configuration")

    if p["toxics"]:
        raise HTTPException(409, "Network fault already active")


def actif(processus):
    return processus is not None and processus.poll() is None


def verifier_concurrence():
    if (
        actif(lab_latency.watchdog_process)
        or actif(lab_disconnection.watchdog_process)
        or actif(watchdog_process)
    ):
        raise HTTPException(409, "Another experiment is active")


def demarrer_watchdog(identifiant):
    dossier = ROOT / "results" / "watchdog"
    dossier.mkdir(parents=True, exist_ok=True)

    signal = (dossier / f"{identifiant}.ready").resolve()
    journal = dossier / f"{identifiant}.log"

    env = os.environ.copy()
    env["CCC_TIMEOUT_WATCHDOG_ARMED"] = "1"
    env["CCC_TIMEOUT_READY_FILE"] = str(signal)

    flags = (
        getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        | getattr(subprocess, "DETACHED_PROCESS", 0)
    )

    with journal.open("x", encoding="utf-8") as sortie:
        processus = subprocess.Popen(
            [str(Path(sys._base_executable).resolve(strict=True)), "-u", str(WATCHDOG), "--watch"],
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=sortie,
            stderr=subprocess.STDOUT,
            creationflags=flags,
            close_fds=True,
            shell=False
        )

    fin = time.monotonic() + 12

    while time.monotonic() < fin:
        if processus.poll() is not None:
            break

        if (
            signal.is_file()
            and signal.read_text(encoding="utf-8").strip() == "READY"
        ):
            return processus, journal

        time.sleep(0.1)

    if actif(processus):
        processus.terminate()

    raise RuntimeError("Timeout watchdog not ready")


def injecter():
    configuration = {
        "name": TOXIC,
        "type": "timeout",
        "stream": "downstream",
        "toxicity": 1.0,
        "attributes": {"timeout": 0}
    }

    requete = URLRequest(
        URL + "/toxics",
        data=json.dumps(configuration).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with http.open(requete, timeout=8) as r:
        if r.status not in (200, 201):
            raise RuntimeError("Injection rejected")

    p = lire_proxy()

    if (
        p.get("enabled") is not True
        or len(p.get("toxics", [])) != 1
        or p["toxics"][0].get("name") != TOXIC
        or p["toxics"][0].get("type") != "timeout"
    ):
        raise RuntimeError("Timeout injection not confirmed")


def secours():
    try:
        resultat = subprocess.run(
            [
                "powershell.exe", "-NoProfile",
                "-NonInteractive", "-ExecutionPolicy",
                "Bypass", "-File", str(URGENCE)
            ],
            cwd=str(ROOT),
            capture_output=True,
            timeout=50,
            shell=False
        )

        p = lire_proxy()

        return (
            resultat.returncode == 0
            and p.get("enabled") is True
            and p.get("upstream") == "oracle-lab:1521"
            and p.get("toxics") == []
        )
    except Exception:
        return False


@router.options("/timeout/start", include_in_schema=False)
def options_timeout(request: Request):
    adresse = request.client.host if request.client else None

    if (
        adresse not in ("127.0.0.1", "::1")
        or request.headers.get("origin") != ORIGIN
        or request.headers.get("access-control-request-method") != "POST"
    ):
        raise HTTPException(403, "Preflight denied")

    entetes = {
        x.strip().lower()
        for x in request.headers.get(
            "access-control-request-headers", ""
        ).split(",") if x.strip()
    }

    if not entetes.issubset({"x-lab-confirm", "content-type"}):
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


@router.post("/timeout/start")
def lancer_timeout(request: Request, response: Response):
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

        verifier_concurrence()
        verifier_proxy()

        # Verification SQL en lecture seule.
        lab_latency.verifier_oracle()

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
            raise HTTPException(503, "Watchdog startup failed")

        try:

            protection.injecter_protege(
                identifiant,
                "connection_timeout",
                watchdog_process,
                token,
                injecter,
                deadline
            )

        except Exception:

            restaure = protection.restauration_secours(
                identifiant,
                "connection_timeout"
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
        resultat = {
            "experiment_id": identifiant,
            "timestamp_utc": datetime.now(
                timezone.utc
            ).isoformat(),
            "scenario": "connection_timeout",
            "maximum_duration_s": 15,
            "schema": "LOGISTIQUE_LOAD_TEST",
            "status": "started",
            "watchdog_log": str(journal.relative_to(ROOT))
        }

        try:
            dossier.mkdir(parents=True, exist_ok=True)
            with (
                dossier / f"timeout_{identifiant}.json"
            ).open("x", encoding="utf-8") as fichier:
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


@router.post("/timeout/close/{experiment_id}")
def fermer_timeout(
    experiment_id: str,
    request: Request
):

    from backend import lab_network_protection as protection

    protection.autoriser_cloture(
        request,
        "CLOSE_LOCAL_TIMEOUT"
    )

    return protection.cloturer_experience(
        experiment_id,
        "connection_timeout"
    )
