# Connection Pool Saturation

## Objectif

Evaluer la resilience de l'application logistique lorsque
toutes les connexions du pool Oracle sont occupees.

## Configuration technique

- Pool applicatif : minimum 1, maximum 5.
- Pool de supervision : minimum 0, maximum 1.
- Timeout acquisition : 3000 ms.
- Duree de maintien : 8 secondes.
- Monitoring hybride : intervalle de 250 ms et evenements.
- Environnement local uniquement.
- Connexions Oracle via Toxiproxy.

## Mecanismes de securite

- Autorisation explicite du scenario.
- Verification des preconditions.
- Confirmation utilisateur.
- Exclusion des experiences simultanees.
- Emergency Stop.
- Liberation des connexions.
- Generation automatique des rapports JSON.

## Resultats fonctionnels

### Saturation normale

- Saturation maximale : 100 %.
- Requete supplementaire : HTTP 503 apres environ 3 secondes.
- Retour a HTTP 200 apres liberation des connexions.

### Emergency Stop du 03/12/2026

- Identifiant : 8f520ae42b52415eb0065813c271d91f
- Statut : CANCELLED.
- Duree totale : 6.312 secondes.
- Connexions acquises : 5/5.
- Connexions liberees : 5/5.
- Connexions occupees apres experience : 0.
- Saturation maximale : 100 %.
- Mesures collectees : 36.
- Erreurs de monitoring : 0.

## Ameliorations apportees

- Separation du pool applicatif et du pool de supervision.
- Stabilisation du bouton Run Experiment.
- Correction du signal Emergency Stop hors experience.
- Surveillance de la saturation en temps reel.

## Test de non-regression

La supervision a correctement detecte une deconnexion Oracle
apres la separation des pools.

Avant : Healthy.
Pendant : Degraded, Oracle indisponible.
Apres : Healthy, aucune perturbation active.

## Conclusion

Le scenario Connection Pool Saturation est valide
fonctionnellement dans le laboratoire local.

Les resultats ne constituent pas une validation
des performances en environnement de production.
