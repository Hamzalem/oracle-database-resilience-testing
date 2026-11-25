
# INC-036 — Arrêt contrôlé du serveur Oracle

## 1. Description
Simulation d'une panne du serveur Oracle Docker afin de tester la disponibilité et la récupération de l'application FastAPI.

## 2. Hypothèse
Pendant l'arrêt d'Oracle, FastAPI doit retourner une erreur HTTP 503. Après redémarrage d'Oracle, l'application doit retrouver son fonctionnement sans redémarrage de FastAPI.

## 3. Environnement
- Base : Oracle Docker — FREEPDB1
- Application : FastAPI
- Pool : python-oracledb
- Conteneur testé : oracle-lab
- Date : 22/11/2026

## 4. Injection de panne
Arrêt contrôlé du conteneur Oracle pendant environ 12 secondes, puis redémarrage.

## 5. Résultats
- Avant la panne : HTTP 200
- Pendant l'arrêt : 3 erreurs HTTP 503
- Première réponse HTTP 200 après redémarrage : 27,32 s
- Récupération confirmée : 31,37 s
- Critère : 3 réponses HTTP 200 consécutives
- FastAPI n'a pas nécessité de redémarrage.

## 6. Impact métier
Pendant l'indisponibilité, l'application ne peut pas consulter normalement les stocks. Les opérations logistiques dépendant d'Oracle sont donc affectées.

## 7. Intégrité des données
Après récupération :
- Stock HP : 45
- Stock Canon : 30
- Stock Samsung : 25

Aucune modification des stocks constatée.

## 8. Améliorations proposées
- Ajouter un indicateur de disponibilité réelle d'Oracle.
- Configurer des alertes Grafana.
- Étudier des retries limités pour les opérations de lecture.
- Améliorer le suivi du temps de récupération.

## 9. Conclusion
Le système a retrouvé son fonctionnement après redémarrage d'Oracle. La récupération a été confirmée en 31,37 secondes depuis la commande de redémarrage, selon notre critère expérimental.

Cette mesure ne constitue pas une garantie de récupération en production.
