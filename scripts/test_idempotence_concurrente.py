
import json
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor

URL = "http://127.0.0.1:8000/orders"

commande = {
    "inventory_id": 1,
    "customer_name": "TEST_CONCURRENCE_LAB_31",
    "quantity_ordered": 1,
    "request_id": "TEST-CONCURRENCE-31-001"
}


def envoyer_commande(numero):
    donnees = json.dumps(commande).encode("utf-8")

    requete = urllib.request.Request(
        URL,
        data=donnees,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(requete, timeout=15) as reponse:
            return numero, reponse.status, reponse.read().decode()

    except urllib.error.HTTPError as erreur:
        return numero, erreur.code, erreur.read().decode()

    except Exception as erreur:
        return numero, "ERREUR", str(erreur)


print("Envoi de deux commandes simultanees...")

with ThreadPoolExecutor(max_workers=2) as executor:
    resultats = list(executor.map(envoyer_commande, [1, 2]))

for numero, statut, message in resultats:
    print(f"\nRequete {numero}")
    print(f"HTTP : {statut}")
    print(f"Reponse : {message}")

print("\nTest termine. Verification Oracle necessaire.")
