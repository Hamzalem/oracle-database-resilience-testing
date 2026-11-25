# INC-002 — Coupure totale de communication avec Oracle

## 1. Description

Simulation d'une coupure réseau entre l'application FastAPI et la base de données Oracle afin d'évaluer la disponibilité du service et son comportement après rétablissement de la connexion.

## 2. Hypothèse

Lorsque la connexion avec Oracle est interrompue, FastAPI doit détecter l'indisponibilité et retourner HTTP 503. Après réactivation du réseau, les requêtes doivent fonctionner sans redémarrage de l'application.

## 3. Environnement

- Base de données : Oracle Docker — FREEPDB1
- Application : Python FastAPI
- Outil d'injection : Toxiproxy
- Proxy : `oracle-proxy`
- Endpoint testé : `GET /inventory`
- Date de l'expérience enregistrée : 18/11/2026

## 4. Injection de panne

Nous avons désactivé temporairement le proxy Toxiproxy pour interrompre les communications entre FastAPI et Oracle.

Des requêtes de consultation du stock ont été envoyées pendant la coupure.

Le proxy a ensuite été réactivé pour vérifier la récupération du service.

## 5. Résultats

**Pendant la coupure :**
- Réponse : HTTP 503
- Temps de réponse mesuré : 81,34 ms
- Service de consultation du stock indisponible

**Après réactivation :**
- Réponse : HTTP 200
- Temps de réponse mesuré : 358,52 ms
- Consultation du stock de nouveau fonctionnelle

Une autre expérience supervisée a également produit 10 réponses HTTP 503 sur 10 tentatives pendant une coupure réseau.

## 6. Impact métier

Pendant la coupure, les employés d'une entreprise logistique ne peuvent plus consulter normalement les informations de stock.

Cette indisponibilité peut retarder la préparation des commandes, la gestion des marchandises et le suivi des opérations.

## 7. Analyse technique

L'application a détecté l'indisponibilité d'Oracle et retourné HTTP 503.

La base Oracle est restée en fonctionnement : seule la communication réseau a été interrompue.

Après réactivation de Toxiproxy, une nouvelle requête a réussi avec HTTP 200.

Le temps de 358,52 ms représente la durée de cette requête réussie, et non le temps total de récupération du service.

## 8. Intégrité des données

Le scénario de consultation utilisait uniquement des requêtes GET.

Aucune modification des données n'était prévue.

Les tests transactionnels réalisés séparément ont également permis de vérifier l'absence de modifications partielles dans les situations étudiées.

## 9. Améliorations proposées

- Ajouter des alertes en cas d'indisponibilité Oracle.
- Mesurer précisément le temps de récupération.
- Mettre en place des tentatives limitées avec délai progressif pour certaines lectures.
- Surveiller le taux d'erreurs HTTP 503 dans Grafana.
- Utiliser les identifiants d'idempotence pour sécuriser les répétitions de commandes.

## 10. Limites

Cette expérience démontre le comportement de l'application pendant une coupure réseau contrôlée.

Le temps exact de récupération n'a pas été mesuré dans ce scénario.

Les résultats ne garantissent pas le même comportement pour toutes les pannes réseau possibles.

## 11. Conclusion

La coupure de communication avec Oracle a provoqué une indisponibilité temporaire de l'application, signalée par HTTP 503.

Après rétablissement du réseau, FastAPI a de nouveau retourné HTTP 200 sans nécessiter de redémarrage.

L'expérience confirme la détection de la panne et la capacité de récupération observée dans notre laboratoire.

## 12. Preuves

- `results/experiences.csv`
- Métriques Prometheus
- Tableau de bord Grafana
- Configuration Toxiproxy