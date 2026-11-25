
import json
from urllib.request import urlopen
from urllib.error import URLError

URL = "http://127.0.0.1:8474/proxies/oracle-proxy"

try:
    with urlopen(URL, timeout=5) as reponse:
        proxy = json.load(reponse)

    print("Connexion a Toxiproxy : OK")
    print("Nom :", proxy["name"])
    print("Active :", proxy["enabled"])
    print("Destination :", proxy["upstream"])
    print("Perturbations :", len(proxy["toxics"]))

    if proxy["enabled"] and not proxy["toxics"]:
        print("Environnement pret pour les tests.")
    else:
        print("Attention : verifier la configuration du proxy.")

except (URLError, TimeoutError, ValueError, KeyError) as erreur:
    print("Erreur de verification :", erreur)
