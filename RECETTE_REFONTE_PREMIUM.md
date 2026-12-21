# Refonte Premium — publication indépendante

La refonte est portée seule sur la branche principale, sans les migrations des lots d'audit. Les règles Firestore existantes autorisent déjà la lecture du réglage aux lecteurs de l'espace et réservent son écriture aux administrateurs : aucune modification des règles sources. Le workflow conserve les calendriers d'abonnement, notifications, exports et générateur autonome existants.

Admin → Accueil → Apparence commune de l'application : sélectionner Premium puis confirmer. En l'absence du document config/apparence, le site garde son interface classique. Retour à Classique par le même menu sans redéploiement ni modification du planning. Six palettes locales et modes clair/sombre/auto conservés. Les appareils hors ligne suivent le dernier état connu jusqu'à la reconnexion.

Recette sur données fictives uniquement : tests existants, Chromium/WebKit, lecture et permissions Firestore en émulateur. Vérifier visuellement les écrans sur les appareils réels après publication. Les migrations des lots d'audit restent en attente de recette distincte, notamment celle des calendriers privés.

## Interface Moderne (V3)

Le choix « Moderne » remplace Premium en conservant la valeur Firestore historique
`premium` : activation automatique sur les comptes où l'équipe avait sélectionné
Premium, aucun changement de format ni de données. Le retour « Classique (style
initial) » reste réservé à l'administrateur, au même emplacement.

Sur téléphone, Mon planning resserre les journées et place les demi-journées
côte à côte, tout en gardant les bandeaux RCP et astreinte. Général → Tableau
regroupe les demi-journées par date, avec choix du site et de trois postes, et
option tableau complet. Général → Par médecin transpose la semaine, différencie
les modalités par une teinte et réserve le bleu foncé aux affectations propres.
Les jours fériés non planifiés sont regroupés ; un férié réellement travaillé
reste affiché. Les états fermé, non programmé, disponible, repos, absent,
indisponible, télétravail et doublon restent distincts. Les autres vues conservent
leurs outils et la couche de style Moderne. Le format original reste disponible
sur ordinateur et en classique. Pas de modification des règles ou du moteur.
