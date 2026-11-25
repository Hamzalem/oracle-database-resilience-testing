"""Etape 39.3 - Generer trois graphiques a partir des mesures reelles.

Lecture seule : results/indicateurs_39.csv
Sorties : results/graphique_39_temps_moyen.png
          results/graphique_39_p95.png
          results/graphique_39_taux_succes.png

Usage : python scripts/generer_graphiques_39.py
Dependance : matplotlib (pip install matplotlib)
"""

import csv
import re
import unicodedata
from pathlib import Path

try:
    import matplotlib.pyplot as plt
except ImportError as exc:
    raise SystemExit("Matplotlib n'est pas installe dans cet environnement : python -m pip install matplotlib") from exc


ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"
INPUT = RESULTS / "indicateurs_39.csv"

SCENARIOS = {
    "arret_oracle": "Arret Oracle",
    "pool_sature": "Saturation du pool",
    "reset_tcp": "Reset TCP",
}
PHASES = {
    "avant": "Avant",
    "pendant_arret": "Pendant l'arret",
    "phase_reprise": "Phase de reprise",
    "concurrence": "Concurrence",
    "pendant": "Pendant la panne",
    "apres": "Apres",
}


def cle_normalisee(nom):
    texte = unicodedata.normalize("NFKD", str(nom))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "_", texte.lower()).strip("_")


def champ(ligne, *noms):
    valeurs = {cle_normalisee(k): v for k, v in ligne.items()}
    for nom in noms:
        cle = cle_normalisee(nom)
        if cle in valeurs and valeurs[cle] is not None:
            return valeurs[cle]
    raise ValueError(
        f"Colonne manquante : {noms}. Colonnes trouvees : {list(ligne)}"
    )


def nombre(valeur):
    return float(str(valeur).strip().replace(" ", "").replace(",", "."))


def lire_csv():
    if not INPUT.is_file():
        raise FileNotFoundError(f"Fichier introuvable : {INPUT}")
    with INPUT.open("r", encoding="utf-8-sig", newline="") as fichier:
        extrait = fichier.read(2048)
        fichier.seek(0)
        try:
            dialecte = csv.Sniffer().sniff(extrait, delimiters=",;\t")
        except csv.Error:
            dialecte = csv.excel
        lignes = list(csv.DictReader(fichier, dialect=dialecte))

    if not lignes:
        raise ValueError("Le fichier CSV ne contient aucune mesure.")

    mesures = []
    for ligne in lignes:
        scenario = champ(ligne, "scenario")
        phase = champ(ligne, "phase")
        mesures.append({
            "label": f"{SCENARIOS.get(scenario, scenario)} - {PHASES.get(phase, phase)}",
            "n": int(nombre(champ(ligne, "requêtes", "requetes", "nombre_requetes"))),
            "success": int(nombre(champ(ligne, "succes_http_2xx"))),
            "mean": nombre(champ(ligne, "temps_moyen_ms")),
            "p95": nombre(champ(ligne, "p95_ms", "temps_p95_ms", "latence_p95_ms")),
            "rate": nombre(champ(ligne, "taux_succes_pct")),
        })
    return mesures


def dessiner(mesures, valeur, titre, axe_x, nom, formater, limite=None, note=""):
    etiquettes = [m["label"] for m in mesures]
    valeurs = [m[valeur] for m in mesures]
    maximum = max(valeurs) if valeurs else 1
    figure, ax = plt.subplots(figsize=(12, 6.3))
    positions = list(range(len(mesures)))
    ax.barh(positions, valeurs)
    ax.set_yticks(positions, labels=etiquettes)
    ax.invert_yaxis()
    ax.set_title(titre, fontsize=14, pad=14)
    ax.set_xlabel(axe_x)
    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    borne = limite if limite is not None else max(maximum * 1.32, 1)
    ax.set_xlim(0, borne)

    for i, (mesure, v) in enumerate(zip(mesures, valeurs)):
        etiquette = formater(v, mesure)
        ax.text(v + borne * 0.012, i, etiquette, va="center", fontsize=9)

    if note:
        figure.text(0.48, 0.018, note, ha="center", fontsize=9)
    figure.tight_layout(rect=[0, 0.06 if note else 0, 1, 1])
    destination = RESULTS / nom
    figure.savefig(destination, dpi=170, bbox_inches="tight")
    plt.close(figure)
    print(f"[GRAPHIQUE] {destination}")


def main():
    mesures = lire_csv()
    print(f"[SOURCE] {INPUT}")
    print(f"[MESURES] {len(mesures)} lignes lues")
    dessiner(
        mesures, "mean", "Temps moyen de reponse par scenario et phase",
        "Temps moyen (millisecondes)", "graphique_39_temps_moyen.png",
        lambda v, m: f"{v:.2f} ms (n={m['n']})",
        note="Temps calcules sur toutes les reponses, y compris les erreurs HTTP."
    )
    dessiner(
        mesures, "p95", "P95 de la duree des reponses par scenario et phase",
        "P95 (millisecondes)", "graphique_39_p95.png",
        lambda v, m: f"{v:.2f} ms (n={m['n']})",
        note="P95 descriptif seulement : peu de mesures par phase, parfois n=1."
    )
    dessiner(
        mesures, "rate", "Taux de reussite HTTP 2xx par scenario et phase",
        "Reponses HTTP 2xx (%)", "graphique_39_taux_succes.png",
        lambda v, m: f"{v:.2f}% ({m['success']}/{m['n']})",
        limite=124,
        note="Taux de reussite dans chaque phase du test, et non disponibilite en production."
    )
    print("[OK] Trois graphiques crees a partir du CSV, sans appel a Oracle.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
