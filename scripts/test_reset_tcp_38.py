"""Projet Oracle Resilience - test controle de reset TCP via Toxiproxy.

Sans --run : aucune injection ni requete HTTP.
Avec --run : requetes GET /inventory uniquement, injection temporaire
sur le proxy de laboratoire et nettoyage en finally.
"""

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
RESULT_FILE = ROOT / "results" / "reset_tcp_38.json"
API_URL = "http://127.0.0.1:8000/inventory"
ADMIN = "http://127.0.0.1:8474/proxies/oracle-proxy"
TOXIC_NAME = "reset_peer_lab38"
UA = "Oracle-Resilience-Lab/1.0"


def http(url, *, method="GET", payload=None, timeout=8):
    headers = {"User-Agent": UA}
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    start = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            code = response.status
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as error:
        code = error.code
        body = error.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        code = None
        body = str(error)
    return {"http_status": code, "duration_ms": round((time.monotonic() - start) * 1000, 2), "detail": body[:240]}


def admin_json(url, *, method="GET", payload=None):
    response = http(url, method=method, payload=payload, timeout=6)
    code = response["http_status"]
    if code is None or not 200 <= code < 300:
        raise RuntimeError(f"Toxiproxy {method} : HTTP {code}, {response['detail']}")
    if not response["detail"]:
        return {}
    return json.loads(response["detail"])


def verify_lab_environment():
    if not ENV_FILE.is_file():
        raise RuntimeError("Fichier .env introuvable.")
    lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    dsn_values = [line.split("=", 1)[1].strip().strip('"\'')
                  for line in lines if line.strip().startswith("DB_DSN=")]
    if dsn_values != ["127.0.0.1:21521/FREEPDB1"]:
        raise RuntimeError("DB_DSN ne pointe pas vers Oracle Docker via Toxiproxy.")
    proxy = admin_json(ADMIN)
    if proxy.get("enabled") is not True or proxy.get("upstream") != "oracle-lab:1521":
        raise RuntimeError("Le proxy Oracle n'est pas correctement active.")
    if proxy.get("toxics"):
        raise RuntimeError("Des toxics existent deja : nettoyer manuellement avant le test.")
    baseline = http(API_URL)
    if baseline["http_status"] != 200:
        raise RuntimeError(f"API non disponible avant injection : {baseline['http_status']}")
    print(f"[BASELINE] HTTP 200 | {baseline['duration_ms']} ms", flush=True)
    return baseline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="Declencher le reset TCP controle")
    args = parser.parse_args()
    if not args.run:
        print("MODE SECURITE : aucune panne injectee, aucune requete HTTP envoyee.")
        print("Pour lancer le test controle : python scripts/test_reset_tcp_38.py --run")
        return 0

    record = {"scenario": "reset_peer_downstream", "timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "results_during_failure": [], "results_after_recovery": []}
    toxic_attempted = False
    try:
        record["baseline"] = verify_lab_environment()
        print("[INJECTION] Ajout temporaire de reset_peer (downstream, timeout 0 ms).", flush=True)
        toxic_attempted = True  # nettoyage meme si le POST reussit mais sa reponse est perdue
        admin_json(ADMIN + "/toxics", method="POST", payload={
            "name": TOXIC_NAME,
            "type": "reset_peer",
            "stream": "downstream",
            "toxicity": 1.0,
            "attributes": {"timeout": 0},
        })
        for index in range(1, 6):
            sample = http(API_URL, timeout=8)
            record["results_during_failure"].append(sample)
            print(f"[PANNE {index}/5] HTTP {sample['http_status']} | {sample['duration_ms']} ms", flush=True)
            time.sleep(0.3)
    except Exception as error:
        record["error"] = str(error)
        print(f"[ERREUR] {error}", flush=True)
    finally:
        if toxic_attempted:
            print("[NETTOYAGE] Suppression du toxic reset_peer...", flush=True)
            try:
                response = http(ADMIN + "/toxics/" + TOXIC_NAME, method="DELETE", timeout=6)
                if response["http_status"] not in (200, 204, 404):
                    raise RuntimeError(f"Suppression HTTP {response['http_status']}: {response['detail']}")
                proxy = admin_json(ADMIN)
                if any(t.get("name") == TOXIC_NAME for t in proxy.get("toxics", [])):
                    raise RuntimeError("Toxic toujours present apres suppression")
                record["cleanup_ok"] = True
                print("[NETTOYAGE] Toxic supprime, proxy actif :", proxy.get("enabled"), flush=True)
            except Exception as error:
                record["cleanup_ok"] = False
                record["cleanup_error"] = str(error)
                print(f"[ALERTE] NETTOYAGE NON CONFIRME : {error}", flush=True)
                print("ACTION MANUELLE : verifier via GET /proxies/oracle-proxy et supprimer reset_peer_lab38.", flush=True)

        if record.get("cleanup_ok"):
            for index in range(1, 4):
                sample = http(API_URL)
                record["results_after_recovery"].append(sample)
                print(f"[REPRISE {index}/3] HTTP {sample['http_status']} | {sample['duration_ms']} ms", flush=True)
                time.sleep(0.6)
        RESULT_FILE.parent.mkdir(parents=True, exist_ok=True)
        RESULT_FILE.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[FICHIER] {RESULT_FILE}", flush=True)
        print("[NOTE] Test de lecture seule : aucune commande creee.", flush=True)
    return 0 if record.get("cleanup_ok") and "error" not in record else 1


if __name__ == "__main__":
    raise SystemExit(main())
