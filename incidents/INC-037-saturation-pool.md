# INC-037 — Saturation du pool de connexions Oracle

## 1. Description
Simulation d'une saturation du pool Oracle afin d'observer le comportement de FastAPI lorsque toutes les connexions disponibles sont occupées.

## 2. Hypothèse
Lorsque les cinq connexions Oracle sont utilisées, une sixième requête doit attendre une connexion disponible. Si le délai d'attente de trois secondes est dépassé, l'application doit retourner HTTP 503.

## 3. Environnement
- Base de données : Oracle Docker — FREEPDB1
- Application : Python FastAPI
- Pool : python-oracledb
- Nombre maximal de connexions : 5
- Timeout d'attente : 3 000 ms
- Date : 22/11/2026

## 4. Injection de panne
Six requêtes simultanées ont été envoyées vers `/lab/pool-hold`.

Chaque connexion obtenue était volontairement occupée pendant huit secondes, afin de simuler une saturation du pool.

## 5. Résultats
- Requêtes exécutées : 6
- Réponses HTTP 200 : 5
- Réponses HTTP 503 : 1
- Taux de réussite : 83,33 %
- Durée de la requête échouée : 3,035 secondes
- Temps moyen de réponse : 7 415,17 ms
- P95 : 8 466,75 ms

Les mesures incluent les réponses réussies et les erreurs HTTP.

## 6. Impact métier
Une saturation du pool peut ralentir les opérations logistiques et provoquer des erreurs temporaires. Les utilisateurs risquent de rencontrer des délais importants pour consulter les stocks ou effectuer leurs opérations.

## 7. Intégrité des données
Le test utilisait uniquement des requêtes de lecture.

Aucune commande ni modification du stock n'a été effectuée pendant l'expérience.

## 8. Améliorations proposées
- Surveiller le nombre de connexions utilisées dans le pool.
- Ajouter des alertes en cas de saturation.
- Réduire la durée pendant laquelle les connexions restent occupées.
- Évaluer les paramètres du pool selon la charge réelle.
- Améliorer la gestion des erreurs temporaires.

## 9. Conclusion
L'expérience montre que le pool Oracle applique sa limite de cinq connexions. Une sixième requête a retourné HTTP 503 après environ trois secondes d'attente.

Le comportement observé est conforme à notre configuration. Le test confirme également l'importance de surveiller les connexions et de limiter leur durée d'utilisation.

Ces résultats concernent un environnement de laboratoire et ne constituent pas une garantie de performance en production.