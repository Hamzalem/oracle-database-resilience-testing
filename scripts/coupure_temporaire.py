
import json
import time
from urllib import request

URL = "http://127.0.0.1:8474/proxies/oracle-proxy"
DUREE_COUPURE = 15


def modifier_proxy(actif):
    donnees = json.dumps({"enabled": actif}).encode("utf-8")

    requete = request.Request(
        URL,
        data=donnees,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "User-Agent": "oracle-resilience-lab/1.0",
        },
    )

    with request.urlopen(requete, timeout=5) as reponse:
        resultat = json.load(reponse)

    if resultat["enabled"] != actif:
        raise RuntimeError("Etat du proxy inattendu")

    return resultat


def verifier_proxy():
    requete = request.Request(
        URL,
        headers={"User-Agent": "oracle-resilience-lab/1.0"},
    )

    with request.urlopen(requete, timeout=5) as reponse:
        return json.load(reponse)


def main():
    print("Debut de l'experience de coupure reseau")

    try:
        modifier_proxy(False)
        print("Proxy desactive : coupure en cours")

        time.sleep(DUREE_COUPURE)

    finally:
        print("Tentative de retablissement du proxy...")

        try:
            modifier_proxy(True)
            etat = verifier_proxy()

            if etat["enabled"]:
                print("Proxy reactive avec succes !")
            else:
                print("ATTENTION : proxy toujours desactive !")

        except Exception as erreur:
            print("ERREUR DE RETABLISSEMENT :", erreur)
            print("Verifier et reactiver le proxy manuellement.")

    print("Experience terminee.")


if __name__ == "__main__":
    main()
