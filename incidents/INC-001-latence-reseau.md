# INC-001 — Dégradation des performances par latence réseau

## 1. Description
Simulation d'une augmentation de la latence réseau entre FastAPI et Oracle afin d'évaluer son impact sur les temps de réponse de l'application logistique.

## 2. Hypothèse
L'ajout d'une latence réseau doit augmenter les temps de réponse des consultations de stock. Après suppression de la perturbation, les performances doivent revenir à un niveau proche de la situation initiale.

## 3. Environnement
- Base de données : Oracle Docker — FREEPDB1
- Application : Python FastAPI
- Outil d'injection : Toxiproxy
- Endpoint testé : `GET /inventory`
- Perturbations : 500 ms et 2 000 ms
- Date des expériences : 18/11/2026

## 4. Injection de panne
Deux niveaux de latence ont été appliqués avec Toxiproxy.

Pour chaque expérience, cinq requêtes ont été exécutées avant, pendant et après la perturbation.

## 5. Résultats

**Expérience 1 — Latence de 500 ms**

- Avant : 25,41 ms
- Pendant : 1 520,32 ms
- Après : 17,69 ms
- Réponses : 15 HTTP 200 sur 15

**Expérience 2 — Latence de 2 000 ms**

- Avant : 11,44 ms
- Pendant : 6 436,07 ms
- Après : 7,80 ms
- Réponses : 15 HTTP 200 sur 15

Les valeurs indiquées sont des temps moyens de réponse.

## 6. Impact métier
Une augmentation de la latence ralentit la consultation des stocks et peut dégrader l'expérience utilisateur.

Dans une entreprise logistique, cette situation peut retarder les opérations de suivi des marchandises et de préparation des commandes.

## 7. Analyse technique
Les temps de réponse ont fortement augmenté pendant les deux perturbations.

L'impact est supérieur à la latence injectée, notamment parce qu'une opération Oracle peut nécessiter plusieurs échanges réseau.

Toutes les requêtes ont réussi avec HTTP 200. Le problème observé est donc une dégradation des performances, et non une indisponibilité complète du service.

Après suppression de la perturbation, les temps moyens sont revenus à un niveau faible.

## 8. Intégrité des données
Les expériences utilisaient uniquement des requêtes de lecture.

Aucune modification des commandes ou des stocks n'était prévue.

## 9. Améliorations proposées
- Surveiller le P95 des temps de réponse.
- Définir des seuils d'alerte sur la latence.
- Optimiser les échanges entre FastAPI et Oracle.
- Réduire les requêtes SQL inutiles.
- Évaluer les paramètres de timeout selon les besoins métier.

## 10. Limites
Chaque phase comprend cinq requêtes seulement.

Les résultats décrivent le comportement de notre laboratoire et ne suffisent pas à établir une garantie de performance en production.

## 11. Conclusion
Les expériences montrent qu'une augmentation de la latence réseau provoque une dégradation importante des performances de l'application.

Après suppression des perturbations, les temps de réponse sont redevenus proches des valeurs initiales.

L'application a conservé des réponses HTTP 200 pendant les deux expériences.

## 12. Preuves
- `results/experiences.csv`
- `results/experience_latence_auto.csv`
- `results/graphique_latence.png`