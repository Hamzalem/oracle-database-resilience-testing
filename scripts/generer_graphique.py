
import csv
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt

DOSSIER_PROJET = Path(__file__).resolve().parent.parent
FICHIER_CSV = DOSSIER_PROJET / "results" / "experience_latence_auto.csv"
FICHIER_IMAGE = DOSSIER_PROJET / "results" / "graphique_latence.png"

phases = {
    "avant": [],
    "pendant": [],
    "apres": [],
}

with FICHIER_CSV.open("r", encoding="utf-8", newline="") as fichier:
    lecteur = csv.DictReader(fichier)

    for ligne in lecteur:
        phase = ligne["phase"]
        temps_ms = float(ligne["temps_secondes"]) * 1000
        phases[phase].append(temps_ms)

noms = ["Avant", "Pendant", "Apres"]
moyennes = [
    mean(phases["avant"]),
    mean(phases["pendant"]),
    mean(phases["apres"]),
]

fig, ax = plt.subplots(figsize=(9, 5))

barres = ax.bar(noms, moyennes)

ax.set_title("Impact d'une latence reseau sur FastAPI et Oracle")
ax.set_ylabel("Temps de reponse moyen (ms)")
ax.set_xlabel("Phase de l'experience")
ax.set_ylim(0, max(moyennes) * 1.15)
ax.grid(axis="y", alpha=0.25)
ax.set_axisbelow(True)

for barre, valeur in zip(barres, moyennes):
    ax.text(
        barre.get_x() + barre.get_width() / 2,
        barre.get_height() + max(moyennes) * 0.02,
        f"{valeur:.2f} ms",
        ha="center",
        va="bottom",
    )

plt.tight_layout()
plt.savefig(FICHIER_IMAGE, dpi=200)
plt.close()

print("Graphique genere avec succes !")
print("Fichier :", FICHIER_IMAGE)
