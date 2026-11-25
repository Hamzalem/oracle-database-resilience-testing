
import csv
from pathlib import Path
from statistics import mean

CHEMIN = (
    Path(__file__).resolve().parent.parent
    / "results"
    / "experience_latence_auto.csv"
)

phases = {"avant": [], "pendant": [], "apres": []}

with CHEMIN.open("r", encoding="utf-8", newline="") as fichier:
    lecteur = csv.DictReader(fichier)

    for ligne in lecteur:
        phase = ligne["phase"]
        temps = float(ligne["temps_secondes"])
        phases[phase].append(temps)

print("=== ANALYSE DE RESILIENCE ORACLE ===")

moyennes = {}

for phase, mesures in phases.items():
    moyenne = mean(mesures)
    moyennes[phase] = moyenne

    print(f"\nPhase : {phase}")
    print(f"Nombre de tests : {len(mesures)}")
    print(f"Temps moyen : {moyenne * 1000:.2f} ms")
    print(f"Temps minimum : {min(mesures) * 1000:.2f} ms")
    print(f"Temps maximum : {max(mesures) * 1000:.2f} ms")

facteur = moyennes["pendant"] / moyennes["avant"]

print(f"\nFacteur de ralentissement : x{facteur:.2f}")
print("Analyse terminee.")
