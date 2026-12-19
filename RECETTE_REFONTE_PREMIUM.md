# Refonte Premium — publication indépendante

La refonte est portée seule sur la branche principale, sans les migrations des lots d'audit. Les règles Firestore existantes autorisent déjà la lecture du réglage aux lecteurs de l'espace et réservent son écriture aux administrateurs : aucune modification des règles sources. Le workflow conserve les calendriers d'abonnement, notifications, exports et générateur autonome existants.

Admin → Accueil → Apparence commune de l'application : sélectionner Premium puis confirmer. En l'absence du document config/apparence, le site garde son interface classique. Retour à Classique par le même menu sans redéploiement ni modification du planning. Six palettes locales et modes clair/sombre/auto conservés. Les appareils hors ligne suivent le dernier état connu jusqu'à la reconnexion.

Recette sur données fictives uniquement : tests existants, Chromium/WebKit, lecture et permissions Firestore en émulateur. Vérifier visuellement les écrans sur les appareils réels après publication. Les migrations des lots d'audit restent en attente de recette distincte, notamment celle des calendriers privés.
