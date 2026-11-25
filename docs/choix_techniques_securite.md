# Oracle Resilience — Choix technologiques et sécurité

## 1. Objectif

Notre projet vise à évaluer la résilience d'une application logistique utilisant Oracle Database.

Nous avons construit un laboratoire permettant de simuler des défaillances contrôlées, d'observer leurs conséquences et de mesurer le comportement de l'application pendant et après les incidents.

## 2. Justification des technologies

| Technologie | Rôle | Justification |
|---|---|---|
| Oracle Database Free | Stockage des données logistiques | SGBD relationnel permettant de tester les transactions, les connexions et la récupération |
| Python | Développement des scripts | Langage adapté à l'automatisation et aux tests |
| FastAPI | Application logistique | Framework permettant de créer rapidement des API REST et de mesurer leurs performances |
| python-oracledb | Connexion à Oracle | Gestion des connexions Oracle et du pool de connexions |
| Docker | Infrastructure de laboratoire | Isolation des services et facilitation du déploiement |
| Toxiproxy | Injection de pannes | Simulation contrôlée de perturbations réseau |
| Prometheus | Collecte de métriques | Surveillance des temps de réponse et des erreurs HTTP |
| Grafana | Visualisation | Présentation des indicateurs et observation des incidents |
| Git | Versionnement | Suivi des modifications et partage du code source |

## 3. Choix de l'architecture

Notre architecture repose sur une application FastAPI exécutée sur Windows et plusieurs services exécutés dans Docker.

FastAPI communique avec Oracle à travers Toxiproxy.

Ce choix permet de provoquer des perturbations réseau sans modifier directement le fonctionnement interne de la base Oracle.

Prometheus collecte les métriques FastAPI toutes les cinq secondes. Grafana permet ensuite de les visualiser.

L'utilisation de volumes Docker persistants permet de conserver les données Oracle et la configuration enregistrée de Grafana.

## 4. Sécurité du laboratoire

### 4.1 Isolation de l'environnement

Les expériences sont limitées à un laboratoire local.

Les ports Docker principaux sont publiés sur `127.0.0.1`, afin de ne pas exposer volontairement les services sur le réseau extérieur.

La base Oracle du laboratoire est indépendante de l'installation Oracle 19c présente sur Windows.

### 4.2 Gestion des utilisateurs Oracle

Trois utilisateurs applicatifs ont été utilisés :

| Utilisateur | Utilisation |
|---|---|
| LOGISTIQUE | Application principale |
| LAB_AVANT | Tests avant l'idempotence |
| LAB_APRES | Tests après l'idempotence |

Les utilisateurs de comparaison disposent de schémas indépendants et de quotas de stockage limités.

Les privilèges de création et de connexion nécessaires aux tests ont été accordés. Un audit final des permissions reste à effectuer.

### 4.3 Protection des identifiants

Les paramètres de connexion de l'application principale sont conservés dans un fichier `.env`.

Le fichier `.gitignore` exclut `.env`, l'environnement Python et les sauvegardes locales.

Les mots de passe ne doivent pas être publiés dans le dépôt GitHub.

La vérification des secrets présents dans les scripts et dans l'historique Git reste nécessaire avant publication.

### 4.4 Injection contrôlée des pannes

Toxiproxy permet d'injecter des perturbations sur les connexions réseau Oracle.

Les scénarios comprennent notamment la latence, la coupure de communication et la réinitialisation TCP.

Les tests sont exécutés dans un environnement local autorisé.

L'arrêt d'urgence et le nettoyage automatique des perturbations doivent être documentés et validés avant la démonstration finale.

## 5. Mécanismes de résilience implémentés

### Pool de connexions

L'application utilise un pool Oracle configuré avec un maximum de cinq connexions et un délai d'attente pour leur acquisition.

Les expériences ont montré qu'une saturation entraîne une réponse HTTP 503 lorsque le délai d'attente est dépassé.

### Gestion des erreurs

Lorsqu'une communication Oracle échoue dans les scénarios testés, FastAPI retourne une réponse HTTP 503.

Cette réponse permet de signaler l'indisponibilité temporaire du service.

### Transactions Oracle

Les opérations de création de commande utilisent une transaction comprenant la modification du stock et l'insertion de la commande.

Une expérience de coupure réseau avant COMMIT a confirmé que les données finales étaient restées cohérentes.

### Idempotence

Nous avons ajouté un identifiant `REQUEST_ID` et une contrainte Oracle `UNIQUE`.

La comparaison expérimentale a montré :

- Avant amélioration : deux commandes enregistrées et stock HP passant de 50 à 48.
- Après amélioration : une commande enregistrée et stock HP passant de 50 à 49.

Cette amélioration empêche les doublons dans les scénarios de répétition validés.

## 6. Risques et limites

| Risque | Mesure ou action prévue |
|---|---|
| Perte de connexion Oracle | Gestion des erreurs et surveillance |
| Saturation du pool | Timeout d'acquisition et analyse des connexions |
| Commandes répétées | REQUEST_ID avec contrainte UNIQUE |
| Exposition des identifiants | Variables d'environnement et contrôle des secrets |
| Panne non restaurée | Procédure d'arrêt d'urgence à valider |
| Perte des données Docker | Volumes persistants et sauvegardes à prévoir |
| Indisponibilité prolongée | Mesure de récupération et alertes à améliorer |
| Accès non autorisé | Vérification finale des privilèges et des accès |

## 7. Améliorations futures

Nous prévoyons de renforcer la supervision avec des alertes Grafana, d'améliorer la surveillance de la disponibilité réelle d'Oracle et de compléter les procédures de récupération.

Nous devons également vérifier la reproductibilité de l'installation complète et finaliser les contrôles de sécurité avant la publication GitHub.

## 8. Conclusion

Les technologies choisies permettent de construire un laboratoire de résilience Oracle cohérent avec les objectifs du projet.

L'intégration de FastAPI, Oracle, Toxiproxy, Prometheus et Grafana a permis de réaliser des expériences contrôlées et de produire des résultats mesurables.

Le mécanisme d'idempotence constitue une amélioration concrète, démontrée par une comparaison avant/après.

Les contrôles restant à effectuer sont clairement distingués des fonctionnalités déjà validées.