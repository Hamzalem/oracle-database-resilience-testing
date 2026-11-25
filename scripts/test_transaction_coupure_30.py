"""Test controle : coupure Toxiproxy pendant une transaction Oracle.

IMPORTANT : ce test exige la pause de 10 secondes dans backend/main.py,
reservee au client TEST_TRANSACTION_LAB_30, ET le redemarrage de FastAPI.

Sans argument : controle de securite seulement (aucune commande creee).
Avec --run : une seule commande avec request_id unique, puis coupure.
Toujours verifier Oracle avant un autre essai. Laboratoire Docker uniquement.
"""

import json
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

API_URL = "http://127.0.0.1:8000/orders"
INVENTORY_URL = "http://127.0.0.1:8000/inventory"
PROXY_URL = "http://127.0.0.1:8474/proxies/oracle-proxy"
CUSTOMER = "TEST_TRANSACTION_LAB_30"
HEADERS = {
    "Content-Type": "application/json",
    "User-Agent": "Oracle-Resilience-Lab/1.0",
}
ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend" / "main.py"
RESULTS = ROOT / "results"


def request_http(url, payload=None, method="GET", timeout=8):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers=HEADERS, method=method
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status, response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


def proxy_state():
    status, body = request_http(PROXY_URL)
    if status != 200:
        raise RuntimeError(f"Lecture Toxiproxy HTTP {status}: {body}")
    return json.loads(body)


def set_proxy(enabled):
    status, body = request_http(
        PROXY_URL, {"enabled": enabled}, method="POST", timeout=8
    )
    if status != 200:
        raise RuntimeError(f"Modification Toxiproxy HTTP {status}: {body}")
    state = json.loads(body)
    if state.get("enabled") is not enabled:
        raise RuntimeError(f"Etat inattendu du proxy: {body}")
    print(f"[TOXIPROXY] enabled={enabled}", flush=True)


def preflight():
    if not BACKEND.is_file():
        raise RuntimeError(f"Fichier introuvable: {BACKEND}")
    source = BACKEND.read_text(encoding="utf-8")
    if (
        'commande.customer_name == "TEST_TRANSACTION_LAB_30"' not in source
        or "time.sleep(10)" not in source
    ):
        raise RuntimeError(
            "Pause de 10 s absente du code FastAPI. Ne pas lancer ce test "
            "sur l'API actuelle : la commande pourrait etre validee avant la coupure."
        )

    state = proxy_state()
    if state.get("enabled") is not True or state.get("toxics"):
        raise RuntimeError("Toxiproxy doit etre active et sans toxic avant le test.")
    if state.get("upstream") != "oracle-lab:1521":
        raise RuntimeError("La cible Toxiproxy n'est pas Oracle Docker.")

    status, body = request_http(INVENTORY_URL)
    if status != 200:
        raise RuntimeError(f"API/Oracle indisponible avant injection: HTTP {status}: {body}")
    products = json.loads(body)
    if not any(p.get("inventory_id") == 1 and p.get("quantity", 0) > 0 for p in products):
        raise RuntimeError("Produit 1 absent ou stock insuffisant.")
    print("[OK] Source avec pause, proxy et API verifies.")
    print("[ATTENTION] Il faut aussi avoir REDEMARRE FastAPI apres l'ajout de la pause.")


def create_order(payload, result, started_event):
    started_event.set()
    start = time.monotonic()
    try:
        status, body = request_http(API_URL, payload, method="POST", timeout=35)
        result.update(status=status, body=body)
    except Exception as error:
        result["error"] = repr(error)
    finally:
        result["elapsed_seconds"] = round(time.monotonic() - start, 3)


def save_result(payload, result):
    RESULTS.mkdir(parents=True, exist_ok=True)
    outfile = RESULTS / f"incident_transaction_{payload['request_id']}.json"
    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "request_id": payload["request_id"],
        "request": payload,
        "result": result,
        "note": "Verifier manuellement la commande et le stock directement dans Oracle.",
    }
    outfile.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[LOG] {outfile}")


def main():
    if len(sys.argv) != 2 or sys.argv[1] != "--run":
        print("MODE SECURITE : aucune requete POST ni panne injectee.")
        print("Ce test historique exige une pause serveur de 10 s.")
        print("Executer avec --run UNIQUEMENT apres sa reactivation et le redemarrage FastAPI.")
        return 0

    try:
        preflight()
    except Exception as error:
        print(f"[ARRET SECURITE] {error}")
        return 2

    payload = {
        "inventory_id": 1,
        "customer_name": CUSTOMER,
        "quantity_ordered": 1,
        "request_id": "TEST-TRANSACTION-30-" + uuid4().hex.upper(),
    }
    print("[TEST UNIQUE] request_id =", payload["request_id"])
    print("Ne pas relancer avant verification SQL, meme en cas d'erreur.")

    result = {}
    started_event = threading.Event()
    worker = threading.Thread(
        target=create_order, args=(payload, result, started_event), daemon=True
    )
    try:
        worker.start()
        if not started_event.wait(timeout=3):
            print("[ARRET] Requete non demarree : aucune coupure.")
            return 2
        time.sleep(2)
        if not worker.is_alive():
            print("[ATTENTION] Requete terminee avant injection : aucune coupure.")
        else:
            print("[PANNE] Desactivation Toxiproxy pour 12 secondes...")
            set_proxy(False)
            time.sleep(12)
    except BaseException as error:
        print(f"[INCIDENT] {error}")
    finally:
        try:
            set_proxy(True)
        except Exception as error:
            print(f"[ALERTE CRITIQUE] Reactivation non confirmee : {error}")
            print("Commande de secours PowerShell :")
            print('$json = \'{"enabled":true}\'; $json | curl.exe -X POST http://127.0.0.1:8474/proxies/oracle-proxy -H "Content-Type: application/json" --data-binary "@-"')
        worker.join(timeout=40)
        if worker.is_alive():
            result["warning"] = "Requete potentiellement toujours en cours"
        try:
            result["proxy_enabled_after"] = proxy_state().get("enabled")
        except Exception as error:
            result["proxy_check_error"] = repr(error)
        print("[RESULTAT]", json.dumps(result, ensure_ascii=False))
        try:
            save_result(payload, result)
        except Exception as error:
            print(f"[ALERTE] Impossible d'enregistrer le rapport local : {error}")
        print("Verifier dans Oracle le REQUEST_ID et le stock AVANT tout nouvel essai.")
    if result.get("proxy_enabled_after") is not True:
        return 2
    if result.get("status") != 503:
        print("[A ANALYSER] HTTP 503 non observe ; consulter les logs et les donnees Oracle.")
        return 1
    print("[OBSERVE] HTTP 503. Ce statut ne prouve pas un ROLLBACK.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
