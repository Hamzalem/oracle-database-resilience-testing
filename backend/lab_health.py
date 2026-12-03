"""
Chaos Control Center - Infrastructure Health
Supervision locale en lecture seule.
"""

import json
from datetime import datetime, timezone
from urllib.request import Request as HttpRequest, ProxyHandler, build_opener

from fastapi import APIRouter, HTTPException, Request, Response
from backend import database


router = APIRouter(prefix="/lab", tags=["Local Laboratory"])


def verifier_oracle():
    """Verifie Oracle via le pool de supervision."""

    try:
        if database.pool_supervision is None:
            return {"status": "unavailable"}

        with database.pool_supervision.acquire() as connexion:
            connexion.call_timeout = 3000

            with connexion.cursor() as curseur:
                curseur.execute("SELECT 1 FROM DUAL")
                resultat = curseur.fetchone()

        if resultat and resultat[0] == 1:
            return {"status": "healthy"}

    except Exception:
        pass

    return {"status": "unavailable"}


def lire_url(url, json_attendu=False):
    """Effectue une verification HTTP locale."""

    requete = HttpRequest(
        url,
        headers={"User-Agent": "Oracle-Resilience-Lab/1.0"}
    )

    with build_opener(ProxyHandler({})).open(requete, timeout=2) as reponse:
        if reponse.status != 200:
            raise RuntimeError("Service HTTP indisponible")

        if json_attendu:
            return json.load(reponse)

        return True


def verifier_service_http(url):
    try:
        lire_url(url)
        return {"status": "healthy"}

    except Exception:
        return {"status": "unavailable"}


def verifier_toxiproxy():
    """Verifie le proxy et ses perturbations actives."""

    try:
        proxies = lire_url(
            "http://127.0.0.1:8474/proxies",
            json_attendu=True
        )

        proxy = proxies.get("oracle-proxy")

        if not proxy:
            return {
                "status": "unavailable",
                "proxy_present": False,
                "active_faults": None
            }

        toxics = proxy.get("toxics", [])
        nombre = len(toxics)
        actif = proxy.get("enabled") is True

        if not actif:
            statut = "unavailable"
        elif nombre > 0:
            statut = "degraded"
        else:
            statut = "healthy"

        return {
            "status": statut,
            "proxy_present": True,
            "enabled": actif,
            "active_faults": nombre
        }

    except Exception:
        return {
            "status": "unavailable",
            "proxy_present": None,
            "active_faults": None
        }


@router.get("/health")
def verifier_laboratoire(request: Request, response: Response):
    """Endpoint de supervision accessible localement."""

    adresse = request.client.host if request.client else None

    if adresse not in ("127.0.0.1", "::1"):
        raise HTTPException(
            status_code=403,
            detail="Local laboratory only"
        )

    origine = request.headers.get("origin")

    if origine == "http://127.0.0.1:5500":
        response.headers["Access-Control-Allow-Origin"] = origine
        response.headers["Vary"] = "Origin"

    services = {
        "oracle": verifier_oracle(),
        "fastapi": {"status": "healthy"},
        "toxiproxy": verifier_toxiproxy(),
        "prometheus": verifier_service_http(
            "http://127.0.0.1:9090/-/ready"
        ),
        "grafana": verifier_service_http(
            "http://127.0.0.1:3000/api/health"
        )
    }

    tous_actifs = all(
        service["status"] == "healthy"
        for service in services.values()
    )

    return {
        "timestamp_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "lab_status": (
            "healthy" if tous_actifs else "degraded"
        ),
        "active_faults": services[
            "toxiproxy"
        ]["active_faults"],
        "services": services
    }
