# INC-038 — Réinitialisation TCP avec Toxiproxy

## 1. Description
Simulation d'une interruption brutale des connexions TCP entre l'application FastAPI et la base de données Oracle à l'aide de Toxiproxy.

## 2. Hypothèse
Pendant la perturbation TCP, l'application doit détecter les erreurs de communication et retourner HTTP 503. Après suppression de la panne, elle doit retrouver son fonctionnement sans redémarrage.

## 3. Environnement
- Base de données : Oracle Docker — FREEPDB1
- Application : Python FastAPI
- Outil d'injection : Toxiproxy
- Perturbation : `reset_peer`
- Direction : `downstream`
- Date : 22/11/2026

## 4. Injection de panne
Une perturbation `reset_peer` a été ajoutée au proxy Oracle afin de provoquer une réinitialisation des connexions TCP.

Cinq requêtes GET `/inventory` ont été exécutées pendant la panne. La perturbation a ensuite été supprimée pour tester la récupération.

## 5. Résultats
- Avant la panne : HTTP 200 — 20,02 ms
- Pendant la panne : 5 réponses HTTP 503 sur 5
- Temps moyen pendant la panne : 131,82 ms
- P95 pendant la panne : 319,25 ms
- Après suppression : 3 réponses HTTP 200 sur 3
- Temps moyen après récupération : 107,31 ms
- Nettoyage Toxiproxy : réussi

Les résultats proviennent du fichier `results/reset_tcp_38.json`.

## 6. Impact métier
Une réinitialisation TCP peut interrompre les communications entre l'application et Oracle.

Pendant cette expérience, les consultations de stock ont échoué. Dans un système logistique réel, cela pourrait empêcher temporairement les employés de consulter les produits disponibles.

## 7. Intégrité des données
Le test utilisait uniquement des requêtes de lecture.

Aucune nouvelle commande n'a été créée et aucune modification des stocks n'était prévue.

Après suppression de la perturbation, les consultations ont de nouveau réussi.

## 8. Analyse de la récupération
Après suppression du `reset_peer`, trois requêtes consécutives ont retourné HTTP 200.

La première requête réussie a pris 270,17 ms. Cette valeur correspond à son temps de réponse et non au temps total de récupération du service.

Le délai précis de récupération n'a pas été mesuré dans cette expérience.

## 9. Améliorations proposées
- Ajouter des tentatives de reconnexion limitées pour les lectures.
- Surveiller les erreurs de communication Oracle.
- Mesurer précisément le délai de récupération.
- Ajouter des alertes Grafana pour les erreurs HTTP 503.
- Éviter de répéter automatiquement les transactions d'écriture sans identifiant d'idempotence.

## 10. Conclusion
L'expérience a montré que FastAPI détecte les réinitialisations TCP en retournant HTTP 503.

Après suppression de la perturbation, les trois requêtes de récupération ont réussi sans redémarrage de l'application.

Ce résultat confirme la capacité de récupération observée dans notre environnement de laboratoire. Les mesures restent limitées à un petit nombre de requêtes.
