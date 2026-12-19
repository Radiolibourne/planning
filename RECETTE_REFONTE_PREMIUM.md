# Refonte Premium — recette avant publication

La couche graphique est commune à toutes les rubriques en ligne, y compris les écrans d’administration. Les fonctions de calcul, les données des plannings, les absences, les RCP, les exports, les calendriers et les sauvegardes restent inchangés. Le générateur autonome est inchangé.

## Activation et retour arrière

- Le document `espaces/{code}/config/apparence` contient uniquement `{version:1, interface:"classique"|"premium"}`.
- Par défaut (document inexistant, valeur inconnue, lecture refusée), l'interface classique reste active.
- Admin → Accueil → Apparence commune de l'application : choisir Premium puis confirmer. Les clients connectés reçoivent le changement via le même abonnement Firestore que les données du planning. Les utilisateurs hors connexion suivent leur dernier état connu jusqu'à la reconnexion.
- Revenir à Classique par le même menu. Ne nécessite ni déploiement, ni restauration, ni modification du planning.
- Les six palettes et les modes clair/sombre/automatique restent des préférences locales. Le choix de l'interface est collectif et son écriture est réservée aux administrateurs par les règles Firestore.
- Aucun changement des règles en production n'est requis avant la validation de la PR ; au déploiement, publier les règles avant le site, selon le workflow.

## Recette fonctionnelle (données exclusivement fictives)

- Vue individuelle : RCP écrites en toutes lettres « RCP » et horaires conservés ; astreinte visible.
- Postes par poste / par personne : navigation par jour, filtres, surlignage du médecin connecté.
- Général : semaine, tableau, par médecin, RCP ; toutes les colonnes accessibles. Sur mobile, groupes de trois colonnes par défaut, tableau intégral en option. Exports complets inchangés.
- Astreintes, congés, absences, calendrier, administration et sous-rubriques existantes : vérifier la navigation et la lisibilité.
- 320, 390, 430 et 1440 px, Chromium et WebKit, palettes et modes.
- Tester l'activation, le retour classique et le refus d'écriture non-administrateur ; vérifier également sur deux appareils distincts avant livraison.
- Vérifier les couleurs de poste fermé, télétravail, repos, absence et sous-effectif, y compris en mode sombre.
- Les tests navigateur sont réalisés par la CI si les exécutables locaux sont absents. Aucune recette de production ni accès aux données réelles.

## Conditions de publication

Ne fusionner qu'après succès des tests CI et validation visuelle par l'administrateur. La refonte est préparée sur une branche distincte, basée sur les correctifs d'audit. Le réglage de repli ne revient pas sur les correctifs de sécurité.
