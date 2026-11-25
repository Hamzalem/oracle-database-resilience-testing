"""Test controle de saturation du pool Oracle utilise par FastAPI.

Aucune ecriture en base : utilise uniquement GET /inventory et GET /lab/pool-hold.
A lancer sur le laboratoire local, avec ENABLE_POOL_LAB=1 dans le
processus qui a demarre FastAPI et l'endpoint temporaire installe.
"""

import json
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

API = "http://127.0.0.1:8000"
TOXIPROXY = "http://127.0.0.1:8474/proxies/oracle-proxy"
N_REQUESTS = 6
USER_AGENT = "Oracle-Resilience-Lab/1.0"
RESULTS = Path(__file__).resolve().parent.parent / "results" / "pool_saturation_37.json"


def get(url, timeout=20):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="GET")
    start = time.perf_counter()
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = response.status
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        status = exc.code
        body = exc.read().decode("utf-8", errors="replace")
    except Exception as exc:
        status = None
        body = f"{type(exc).__name__}: {exc}"
    return {"http_status": status, "seconds": round(time.perf_counter() - start, 3), "body": body}


def verify():
    proxy = get(TOXIPROXY, 5)
    if proxy["http_status"] != 200:
        raise RuntimeError(f"Toxiproxy inaccessible: {proxy}")
    config = json.loads(proxy["body"])
    if not config.get("enabled") or config.get("toxics"):
        raise RuntimeError("Le proxy doit etre actif et sans toxics pour cette experience.")

    inventory = get(f"{API}/inventory", 8)
    if inventory["http_status"] != 200:
        raise RuntimeError(f"FastAPI/Oracle non prets: {inventory}")
    print(f"[BASELINE] /inventory : HTTP 200 en {inventory['seconds']:.3f} s", flush=True)

    print("[PRETEST] Verification de /lab/pool-hold (8 s)...", flush=True)
    hold = get(f"{API}/lab/pool-hold", 15)
    if hold["http_status"] != 200:
        raise RuntimeError(
            f"Endpoint de laboratoire non disponible (HTTP {hold['http_status']}). "
            "Verifier ENABLE_POOL_LAB=1 et le redemarrage de FastAPI. "
            f"Detail: {hold['body']}"
        )
    print(f"[PRETEST] HTTP 200, duree {hold['seconds']:.3f} s", flush=True)


def run_one(index, barrier):
    try:
        barrier.wait(timeout=10)
        result = get(f"{API}/lab/pool-hold", 20)
        result["request"] = index
        return result
    except Exception as exc:
        return {"request": index, "http_status": None, "seconds": None, "body": f"{type(exc).__name__}: {exc}"}


def main():
    if sys.argv[1:] != ["--run"]:
        print("MODE SECURITE : aucun test lance.")
        print("Pour tester : python scripts/test_saturation_pool_37.py --run")
        return 0

    try:
        verify()
    except Exception as exc:
        print(f"[ARRET SECURITE] {exc}")
        return 1

    print(f"[TEST] Envoi simultane de {N_REQUESTS} requetes GET /lab/pool-hold...", flush=True)
    barrier = threading.Barrier(N_REQUESTS)
    started_at = datetime.now(timezone.utc).isoformat()
    with ThreadPoolExecutor(max_workers=N_REQUESTS) as executor:
        futures = [executor.submit(run_one, i, barrier) for i in range(1, N_REQUESTS + 1)]
        responses = sorted((future.result() for future in futures), key=lambda row: row["request"])

    for item in responses:
        code = item["http_status"] if item["http_status"] is not None else "RESEAU"
        duration = f"{item['seconds']:.3f}" if item["seconds"] is not None else "n/a"
        print(f"[REQ {item['request']}] HTTP {code} | {duration} s | {item['body'][:160]}")

    counts = Counter(str(item["http_status"]) if item["http_status"] is not None else "RESEAU" for item in responses)
    output = {
        "scenario": "pool_saturation_37",
        "timestamp_utc": started_at,
        "pool_max_configured": 5,
        "pool_wait_timeout_ms_configured": 3000,
        "concurrent_requests": N_REQUESTS,
        "hold_seconds_configured": 8,
        "summary": dict(counts),
        "responses": responses,
    }
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    RESULTS.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[RESULTATS] {dict(counts)}")
    print(f"[FICHIER] {RESULTS}")
    print("[NOTE] Le test ne modifie aucune donnee Oracle.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
