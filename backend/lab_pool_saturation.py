
"""
Chaos Control Center - Connection Pool Saturation.
Laboratoire local uniquement.
"""

import os

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse

from backend import database, lab_pool_safety

router = APIRouter(
    prefix="/lab",
    tags=["Pool Saturation"]
)

ORIGIN = "http://127.0.0.1:5500"
EXPECTED_SCHEMA = "LOGISTIQUE_LOAD_TEST"
EXPECTED_DSN = "127.0.0.1:21521/FREEPDB1"

MAX_CONNECTIONS = 5
HOLD_SECONDS = lab_pool_safety.HOLD_SECONDS


def verifier_acces_local(request):
    adresse = request.client.host if request.client else None

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(403, "Local laboratory only")

    origine = request.headers.get("origin")

    if origine is not None and origine != ORIGIN:
        raise HTTPException(403, "Origin not authorized")


def verifier_environnement():
    if (
        os.getenv("DB_USER") != EXPECTED_SCHEMA
        or os.getenv("DB_DSN") != EXPECTED_DSN
    ):
        raise HTTPException(
            403,
            "Invalid Oracle laboratory configuration"
        )


@router.get("/pool/status")
def consulter_pool(request: Request):

    verifier_acces_local(request)
    verifier_environnement()

    pool = database.pool

    if pool is None:
        raise HTTPException(503, "Oracle pool unavailable")

    informations = {
        "scenario": "connection_pool_saturation",
        "pool_min": pool.min,
        "pool_max": pool.max,
        "pool_opened": pool.opened,
        "pool_busy": pool.busy,
        "wait_timeout_ms": pool.wait_timeout,
        "hold_seconds": HOLD_SECONDS,
        "stop_requested": lab_pool_safety.arret_demande(),
        "execution_enabled": (
            os.getenv("ENABLE_LOCAL_CHAOS") == "1"
            and os.getenv("ENABLE_LOCAL_POOL_SATURATION") == "1"
            and os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") == "1"
        )
    }

    entetes = {"Cache-Control": "no-store"}

    if request.headers.get("origin") == ORIGIN:
        entetes["Access-Control-Allow-Origin"] = ORIGIN
        entetes["Vary"] = "Origin"

    return JSONResponse(
        content=informations,
        headers=entetes
    )


# ==========================================
# POOL SATURATION - SAFETY PRECONDITIONS
# ==========================================

from backend import lab_latency, lab_disconnection, lab_timeout
from backend.lab_experiment_guard import launch_lock


def verifier_autorisation_pool(request):
    verifier_acces_local(request)
    verifier_environnement()

    if os.getenv("ENABLE_LOCAL_CHAOS") != "1":
        raise HTTPException(403, "Chaos experiments disabled")

    if os.getenv("ENABLE_LOCAL_POOL_SATURATION") != "1":
        raise HTTPException(403, "Pool saturation disabled")

    if os.getenv("ENABLE_LOCAL_EMERGENCY_STOP") != "1":
        raise HTTPException(403, "Emergency Stop disabled")

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    if request.headers.get("x-lab-confirm") != "START_LOCAL_POOL":
        raise HTTPException(403, "Confirmation required")


def verifier_preconditions_pool():

    from backend.lab_experiment_guard import shutdown_active, network_recovery_pending

    if network_recovery_pending():
        raise HTTPException(409, "Network recovery pending")

    if shutdown_active():
        raise HTTPException(
            409,
            "Oracle Shutdown or recovery still active"
        )

    if lab_pool_safety.experience_active():
        raise HTTPException(409, "Pool experiment already active")

    processus = (
        lab_latency.watchdog_process,
        lab_disconnection.watchdog_process,
        lab_timeout.watchdog_process
    )

    if any(
        p is not None and p.poll() is None
        for p in processus
    ):
        raise HTTPException(409, "Network experiment active")

    lab_timeout.verifier_proxy()

    pool = database.pool

    if pool is None:
        raise HTTPException(503, "Oracle pool unavailable")

    if pool.max != MAX_CONNECTIONS:
        raise HTTPException(409, "Unexpected pool capacity")

    if pool.wait_timeout != 3000:
        raise HTTPException(409, "Unexpected pool timeout")

    lab_latency.verifier_oracle()

    if pool.busy != 0:
        raise HTTPException(409, "Oracle pool currently busy")

    return pool


# ==========================================
# POOL CONNECTION WORKER
# ==========================================

import time
import oracledb


def occuper_connexion(pool, numero, collecteur=None):

    debut = time.monotonic()

    resultat = {
        "connection": numero,
        "acquired": False,
        "released": False,
        "cancelled": False,
        "status": "pending",
        "release_failed": False
    }

    try:

        if lab_pool_safety.arret_demande():

            resultat["cancelled"] = True
            resultat["status"] = "cancelled"

            return resultat

        with pool.acquire() as connexion:

            resultat["acquired"] = True

            try:

                if collecteur is not None:
                    collecteur.enregistrer(
                        "acquired",
                        worker=numero
                    )

                connexion.call_timeout = 3000

                if lab_pool_safety.arret_demande():

                    resultat["cancelled"] = True

                else:

                    with connexion.cursor() as curseur:

                        curseur.execute(
                            "SELECT 1 FROM DUAL"
                        )

                        curseur.fetchone()

                    resultat["cancelled"] = (
                        lab_pool_safety.attendre_liberation()
                    )

            except oracledb.Error:

                resultat["status"] = "oracle_error"
                lab_pool_safety.demander_arret()

            except Exception:

                resultat["status"] = "worker_error"
                lab_pool_safety.demander_arret()

        resultat["released"] = True

        if collecteur is not None:

            collecteur.enregistrer(
                "released",
                worker=numero
            )

        if resultat["status"] == "pending":

            resultat["status"] = (
                "cancelled"
                if resultat["cancelled"]
                else "completed"
            )

    except oracledb.Error:

        resultat["status"] = "oracle_error"
        lab_pool_safety.demander_arret()

    except Exception:

        resultat["status"] = "worker_error"
        lab_pool_safety.demander_arret()

    finally:

        if (
            resultat["acquired"]
            and not resultat["released"]
        ):

            resultat["release_failed"] = True

            lab_pool_safety.demander_arret()

        resultat["duration_s"] = round(
            time.monotonic() - debut,
            3
        )

    return resultat


# ==========================================
# POOL WORKERS COORDINATION
# ==========================================

from concurrent.futures import ThreadPoolExecutor, as_completed


def executer_workers_pool(pool, collecteur=None):

    if not lab_pool_safety.experience_active():
        raise RuntimeError("Pool experiment not registered")

    if pool.max != MAX_CONNECTIONS:
        raise RuntimeError("Unexpected pool capacity")

    debut = time.monotonic()

    resultats = []

    with ThreadPoolExecutor(
        max_workers=MAX_CONNECTIONS
    ) as executor:

        futures = {
            (
                executor.submit(
                    occuper_connexion,
                    pool,
                    numero,
                    collecteur
                )
                if collecteur is not None
                else executor.submit(
                    occuper_connexion,
                    pool,
                    numero
                )
            ): numero
            for numero in range(1, MAX_CONNECTIONS + 1)
        }

        for future in as_completed(futures):

            numero = futures[future]

            try:
                resultat = future.result()

            except Exception:
                lab_pool_safety.demander_arret()

                resultat = {
                    "connection": numero,
                    "status": "worker_error",
                    "released": False
                }

            if resultat.get("status") in (
                "oracle_error",
                "worker_error"
            ):
                lab_pool_safety.demander_arret()

            resultats.append(resultat)

    resultats.sort(
        key=lambda item: item["connection"]
    )

    return {
        "scenario": "connection_pool_saturation",
        "workers": MAX_CONNECTIONS,
        "duration_s": round(
            time.monotonic() - debut,
            3
        ),
        "stop_requested": lab_pool_safety.arret_demande(),
        "results": resultats,
        "pool_busy_after": pool.busy
    }


# ==========================================
# POOL SATURATION - MONITORING
# ==========================================

def mesurer_etat_pool(pool):

    capacite = pool.max
    occupees = pool.busy
    ouvertes = pool.opened

    return {
        "timestamp_monotonic": time.monotonic(),
        "pool_max": capacite,
        "pool_opened": ouvertes,
        "pool_busy": occupees,
        "pool_available": max(0, capacite - occupees),
        "utilization_pct": round(
            occupees / capacite * 100,
            2
        ) if capacite > 0 else 0,
        "saturated": capacite > 0 and occupees >= capacite
    }


def analyser_mesures_pool(mesures):

    if not mesures:
        return {
            "samples": 0,
            "peak_busy": None,
            "peak_utilization_pct": None,
            "saturation_detected": False
        }

    return {
        "samples": len(mesures),
        "peak_busy": max(
            m["pool_busy"] for m in mesures
        ),
        "peak_utilization_pct": max(
            m["utilization_pct"] for m in mesures
        ),
        "saturation_detected": any(
            m["saturated"] for m in mesures
        )
    }


# ==========================================
# POOL SATURATION - PERIODIC MONITORING
# ==========================================

import threading

MONITOR_INTERVAL_S = 0.25


def executer_pool_avec_monitoring(pool):

    if not lab_pool_safety.experience_active():
        raise RuntimeError("Pool experiment not registered")

    collecteur = CollecteurMesuresPool(pool)

    fin_monitoring = threading.Event()

    collecteur.enregistrer("initial")

    def surveiller():

        while not fin_monitoring.wait(
            MONITOR_INTERVAL_S
        ):

            mesure = collecteur.enregistrer(
                "periodic"
            )

            if mesure is None:
                break

    moniteur = threading.Thread(
        target=surveiller,
        name="ccc-pool-monitor",
        daemon=True
    )

    moniteur.start()

    try:

        resultat = executer_workers_pool(
            pool, collecteur
        )

    finally:

        fin_monitoring.set()
        moniteur.join()

    collecteur.enregistrer("final")

    mesures = collecteur.exporter()
    erreurs = collecteur.exporter_erreurs()

    resultat["monitoring"] = (
        analyser_mesures_pool(mesures)
    )

    resultat["monitoring_interval_s"] = (
        MONITOR_INTERVAL_S
    )

    resultat["monitoring_mode"] = "hybrid"

    resultat["monitoring_errors"] = erreurs

    resultat["pool_samples"] = mesures

    resultat["pool_busy_after"] = pool.busy

    resultat["stop_requested"] = (
        lab_pool_safety.arret_demande()
    )

    resultat["monitoring_events"] = {
        evenement: sum(
            mesure["event"] == evenement
            for mesure in mesures
        )
        for evenement in (
            "initial",
            "periodic",
            "acquired",
            "released",
            "final"
        )
    }

    return resultat


# ==========================================
# POOL SATURATION - EXPERIMENT RESULTS
# ==========================================

import json
import uuid

from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def determiner_statut_pool(resultat):

    workers = resultat.get("results", [])
    monitoring = resultat.get("monitoring", {})

    if (
        resultat.get("monitoring_errors")
        or len(workers) != MAX_CONNECTIONS
        or any(
            r.get("status") in ("oracle_error", "worker_error")
            for r in workers
        )
        or any(
            r.get("acquired") and not r.get("released")
            for r in workers
        )
    ):
        return "failed"

    if resultat.get("pool_busy_after") != 0:
        return "inconclusive"

    if (
        resultat.get("stop_requested")
        or any(
            r.get("cancelled")
            for r in workers
        )
    ):
        return "cancelled"

    if (
        monitoring.get("saturation_detected") is True
        and all(
            r.get("status") == "completed"
            and r.get("released") is True
            for r in workers
        )
    ):
        return "completed"

    return "inconclusive"


def preparer_resultat_pool(resultat):

    rapport = dict(resultat)

    rapport["experiment_id"] = uuid.uuid4().hex

    rapport["timestamp_utc"] = datetime.now(
        timezone.utc
    ).isoformat()

    rapport["scenario"] = "connection_pool_saturation"
    rapport["schema"] = EXPECTED_SCHEMA

    rapport["pool_max_configured"] = MAX_CONNECTIONS
    rapport["hold_seconds_configured"] = HOLD_SECONDS

    rapport["status"] = determiner_statut_pool(resultat)

    return rapport


def sauvegarder_resultat_pool(rapport):

    identifiant = uuid.UUID(
        rapport["experiment_id"]
    ).hex

    dossier = ROOT / "results" / "experiments"

    dossier.mkdir(parents=True, exist_ok=True)

    chemin = dossier / f"pool_{identifiant}.json"

    contenu = json.dumps(
        rapport,
        ensure_ascii=False,
        indent=2,
        allow_nan=False
    )

    with chemin.open("x", encoding="utf-8") as sortie:
        sortie.write(contenu)

    return str(chemin.relative_to(ROOT))


# ==========================================
# POOL SATURATION - SECURE ORCHESTRATION
# ==========================================

from backend import lab_safety


def orchestrer_experience_pool(request):

    verifier_autorisation_pool(request)

    if not launch_lock.acquire(blocking=False):
        raise HTTPException(
            409,
            "Experiment launch in progress"
        )

    experience_enregistree = False

    try:

        if not lab_safety.operation_lock.acquire(
            blocking=False
        ):
            raise HTTPException(
                409,
                "Emergency Stop in progress"
            )

        try:

            pool = verifier_preconditions_pool()

            if not lab_pool_safety.commencer_experience():
                raise HTTPException(
                    409,
                    "Pool experiment already active"
                )

            experience_enregistree = True

        finally:
            lab_safety.operation_lock.release()

    finally:
        launch_lock.release()

    try:

        resultat = executer_pool_avec_monitoring(pool)

        rapport = preparer_resultat_pool(resultat)

        chemin = sauvegarder_resultat_pool(rapport)

        return {
            **rapport,
            "result_file": chemin
        }

    except Exception:

        lab_pool_safety.demander_arret()

        raise HTTPException(
            500,
            "Pool experiment execution failed"
        )

    finally:

        if experience_enregistree:
            lab_pool_safety.terminer_experience()


# ==========================================
# POOL SATURATION - FASTAPI ENDPOINT
# ==========================================

@router.post("/pool/start")
def lancer_saturation_pool(request: Request):

    resultat = orchestrer_experience_pool(request)

    return JSONResponse(
        content=resultat,
        headers={
            "Cache-Control": "no-store",
            "Access-Control-Allow-Origin": ORIGIN,
            "Vary": "Origin"
        }
    )


# ==========================================
# POOL SATURATION - CORS PREFLIGHT
# ==========================================

from fastapi.responses import Response


@router.options("/pool/start")
def preflight_pool(request: Request):

    verifier_acces_local(request)

    if request.headers.get("origin") != ORIGIN:
        raise HTTPException(403, "Origin not authorized")

    methode = request.headers.get(
        "access-control-request-method", ""
    ).upper()

    if methode != "POST":
        raise HTTPException(403, "Method not authorized")

    entetes_demandes = {
        entete.strip().lower()
        for entete in request.headers.get(
            "access-control-request-headers", ""
        ).split(",")
        if entete.strip()
    }

    entetes_autorises = {
        "x-lab-confirm",
        "content-type"
    }

    if not entetes_demandes.issubset(
        entetes_autorises
    ):
        raise HTTPException(403, "Headers not authorized")

    return Response(
        status_code=204,
        headers={
            "Access-Control-Allow-Origin": ORIGIN,
            "Access-Control-Allow-Methods": "POST",
            "Access-Control-Allow-Headers":
                "X-Lab-Confirm, Content-Type",
            "Cache-Control": "no-store",
            "Vary":
                "Origin, Access-Control-Request-Method, "
                "Access-Control-Request-Headers"
        }
    )


# ==========================================
# POOL SATURATION - EVENT DRIVEN MONITORING
# ==========================================

class CollecteurMesuresPool:

    def __init__(self, pool):

        self.pool = pool
        self.verrou = threading.Lock()
        self.mesures = []
        self.erreurs = []

    def enregistrer(self, evenement, worker=None):

        with self.verrou:

            try:

                mesure = mesurer_etat_pool(self.pool)

                mesure["event"] = evenement
                mesure["worker"] = worker

                self.mesures.append(mesure)

                return mesure

            except Exception:

                self.erreurs.append(
                    "Pool monitoring failed: " + evenement
                )

                lab_pool_safety.demander_arret()

                return None

    def exporter(self):

        with self.verrou:

            return [
                dict(mesure)
                for mesure in self.mesures
            ]

    def exporter_erreurs(self):

        with self.verrou:

            return list(self.erreurs)
