# CLAUDE.md — Planning du service de radiologie

## Pour qui, pour quoi
- Propriétaire : Ayoub, radiologue, administrateur du planning. **Ce n'est pas un développeur** : répondre en français, en langage simple, et expliquer ce qui change concrètement pour les médecins. Ne jamais lui demander d'écrire du code.
- Service de radiologie hospitalier sur 3 sites : **Libourne** (site principal), **Sainte-Foy-la-Grande**, **Blaye**. Une douzaine de médecins, vacations **matin / après-midi** du lundi au vendredi.
- Trois livrables, construits dans `dist/` :
  - `index.html` : site de l'équipe (Firebase), avec « Mon planning », planning général, absences et administration.
  - `demo.html` : même page en démonstration (données fictives, stockage local au navigateur).
  - `generateur-hors-ligne.html` : générateur autonome sans connexion (classeur → planning Excel + calendriers .ics).

## Règles absolues
1. **Dépôt public : aucune donnée réelle du service.** Jamais le vrai classeur de paramètres, jamais de vraies initiales ou de vrais noms, dans le code, les tests, les exemples ou les messages de commit. Données fictives seulement : DA, DB, IA, IB, SA, SB, SC, OA, OB, OC, SD.
2. **Le code d'équipe et les UID administrateurs ne vont jamais dans le dépôt.** Ils vivent uniquement dans les règles Firestore collées dans la console Firebase. `config/firebase.json` (clé API web, projectId…) est public par nature et peut être commité.
3. **Tous les tests doivent passer** (`python tests/lancer_tests.py`) avant de proposer une modification. Toute nouvelle règle ou fonction s'accompagne d'un test.
4. **Rester compatible avec les données déjà en ligne** : les plannings publiés (`planning/publie`) et les absences déjà saisies doivent rester lisibles après une mise à jour. Pour changer un format, ajouter des champs optionnels ; ne pas renommer ni supprimer.
5. **Toute modification des chemins ou champs Firestore** impose de mettre à jour `firestoreRules()` (`src/online_core.js`, source unique). Les règles sont **publiées automatiquement** par le job `regles` du workflow (`outils/publier_regles.py` → `outils/regles_firestore.js`, API Firebase Rules, secrets `FIREBASE_CLE`, `CODE_EQUIPE`, `ADMIN_UID`) à chaque push sur `main`. Si ces secrets manquent, repli manuel : **Admin → Suivi et sécurité → Sécurité** → Firestore → Règles → coller → Publier. Projet Firebase : `radiolib-5f387`. Une erreur de syntaxe dans les règles fait échouer le job `regles` (Firebase les refuse) : la vérifier dans l'onglet Actions.
6. Interface en **français**, pensée d'abord pour l'**iPhone** (Safari). Pas de défilement horizontal de page.

## Commandes
```bash
pip install -r outils/requirements.txt && python -m playwright install chromium   # une fois
python outils/creer_parametres_exemple.py   # régénère exemple/parametres_exemple.xlsx (si sa structure change)
python outils/construire.py                 # construit dist/ (lit config/firebase.json s'il existe)
python tests/lancer_tests.py                # construit puis lance tous les tests (~1 min)
```
Si Chromium est déjà installé ailleurs, définir `CHROMIUM_PATH`. Les tests n'accèdent jamais au réseau : Firebase y est **simulé** (`tests/test_firebase.py` en mode code d'équipe, `tests/test_comptes.py` en mode comptes avec accès par code désactivé), avec une doublure des modules SDK et un faux serveur qui applique la logique des règles de sécurité. **Toute modification de `firestoreRules()` doit être reportée dans ces faux serveurs.**

## Publication
`.github/workflows/publication.yml` : à chaque push, tests ; sur `main`, si les tests passent, construction puis déploiement sur GitHub Pages (Settings → Pages → Source : GitHub Actions). Une copie de secours du workflow se trouve dans `outils/publication.yml` : si `.github/workflows/publication.yml` manque (dossier caché non envoyé depuis un Mac), la recopier à cet emplacement.

## Architecture (`src/`)
Toutes les pages sont des **fichiers HTML uniques**, sans dépendance externe, à l'exception du SDK Firebase 10.14.1 chargé depuis `www.gstatic.com`, et seulement en mode en ligne. `outils/construire.py` concatène les modules JS dans les modèles HTML (marqueurs `/*__LIBS__*/`, `/*__PARAMS__*/`). Le code JS ne doit jamais contenir la chaîne `</script`.

| Fichier | Rôle |
|---|---|
| `zip.js` | Lecture/écriture ZIP et lecture XLSX (sans bibliothèque) |
| `engine.js` | Lecture du classeur (`readParams`), modèle (`buildProblem`), **optimisation par recuit simulé** (`solve`), contrôles (`checks`), couverture |
| `export.js` | Écriture XLSX avec formules et mises en forme (`exportPlanning`), calendriers .ics (`buildIcs`), lecture d'un planning retouché |
| `online_core.js` | Format du planning publié, stockage Firebase / démonstration, règles Firestore, conflits absences ↔ planning |
| `online.html` | Interface du site (connexion/inscription, onglets Mon planning, Général, Qui est posté, Absences, Admin, assistant de mise en ligne) |
| `pdf.js` | Écriture PDF sans dépendance (Helvetica, accents WinAnsi) et `weekPdf` : PDF de la semaine (page par poste, page par médecin) |
| `app.html` | Interface du générateur hors ligne |
| `pwa/` | Application installable : `sw.js` (service worker), icônes PNG (dessinées par `outils/creer_icones.py`, commitées). Le manifeste est écrit par `construire.py` |

### Comptes individuels (mode en ligne)
Administrateurs : principaux = UID du secret `ADMIN_UID` (inscrits dans les règles, impossibles à retirer depuis le site) ; ajoutés = documents `admins/{uid}` créés par un administrateur depuis Admin → Comptes (« Rendre administrateur » / « Retirer admin »). Un administrateur ne peut pas modifier ses propres droits. « Retirer l'accès » supprime aussi le document `admins/{uid}`.
- Chaque médecin crée son compte (e-mail + mot de passe, Firebase Authentication) → document `demandes/{uid}` `{email, ini, nom, creeLe}`. Aucun e-mail n'est envoyé (sauf « Mot de passe oublié ? », géré par Firebase).
- L'admin valide dans Admin → Comptes : `membres/{uid}` `{email, ini, nom, espace (code d'équipe), role, valideLe, validePar}`. Retirer l'accès = supprimer ce document (effet immédiat).
- À la connexion (`resolveAccount`) : fiche `membres` → espace + initiales fixées ; administrateur détecté par une lecture-sonde `membres/_sonde_admin` (autorisée aux seuls admins) ; sinon écran « demande en attente » (la page s'ouvre seule à la validation).
- L'admin saisit le code d'équipe une fois ; sa propre fiche `membres` (role admin) est alors créée.
- **Compte sans vacations** (organisation, 29/11/2026 ; ne pas dire « secrétariat ») : initiales absentes du classeur (ex. « ORG » dans les tests), validées telles quelles puis « Rendre administrateur ». Absent de `doctorList()`, donc jamais placé (planning, RCP, astreintes) ; Mon planning affiche « Vous n'apparaissez pas dans le planning » + liens Général / Admin. Ne pas l'ajouter dans l'onglet Médecins. Test : `tests/test_comptes.py`.
- **Règles d'avant les comptes** (lecture de sa propre fiche refusée) : `S.legacy` → ancien fonctionnement (connexion = admin), inscriptions bloquées avec un message.
- **Transition** : `codeSeul(code)` dans les règles lit `espaces/{code}/config/acces` (`{codeSeul: bool}`) ; absent = autorisé. L'admin coche/décoche « Accès provisoire par code d'équipe » dans Admin → Comptes (effet immédiat, sans republier les règles). Autorisé : accès sans compte (code d'équipe + « Qui êtes-vous ? »).
- **Plusieurs mois en ligne** : publier ne remplace que la période du brouillon (`fusionnerPublies`, `online_core.js`) ; les jours publiés hors de cette période sont conservés (sauf ceux de plus de `HISTORIQUE_JOURS` avant la semaine en cours, et en dessous de 900 Ko). Titre recalculé (`titreMois`).
- `planning/publie` n'est plus lisible avec le seul code (depuis octobre 2026) : comptes validés (ou accès provisoire) uniquement. GitHub le lit avec la clé de service (`FIREBASE_CLE`) pour les calendriers d'abonnement.

### Sécurité des postes partagés
- Case « Ordinateur partagé (poste de l'hôpital) » à la connexion (`aPartage`, `loginPartage`) : clé locale `planning-radio-partage`. Alors : connexion Firebase en `browserSessionPersistence` (oubliée à la fermeture du navigateur), cache Firestore en mémoire + `clearIndexedDbPersistence`, toutes les autres clés `planning-radio-*` en `sessionStorage` (`ls`, `setPartage`), déconnexion après 30 min sans activité (`verifInactivite`). Passage en mode partagé : rechargement après connexion.
- Liste « Absences de l'équipe » : motif des collègues masqué (« absent ») pour les non-administrateurs ; champ Précision : pas de motif médical (placeholder). Les règles laissent les membres lire les absences (motif compris) : ne pas y mettre de données de santé.
- Mot de passe : 10 caractères minimum à la création d'un compte (Firebase en exige 6).
- `declarations/{uid}` `{ini, aucune: {"<du>_<au>": true}, majLe}` : « Je n'ai aucune absence sur cette période » (relance).
- Démo : pas de comptes (fonctionnement par « Qui êtes-vous ? »).

### Relance des dates limites
Onglet Absences : liste des périodes ouvertes avec l'état de ma déclaration (`periodesADeclarer`) ; « Je n'ai aucune absence » est annulable (`annulerAucune`).
`relanceInfo(c)` : médecins sans absence ni déclaration « aucune absence » sur la période. Admin : liste + lien `mailto:` (destinataires en copie cachée, adresses des comptes validés). Médecin : bandeau dans Mon planning et Absences tant que la date limite est ouverte.

### Excel des médecins / statistiques
L'Excel téléchargé par les médecins (onglet Général) ne contient que le planning (`exportPlanning(..., {equipe: true})` : Planning par poste, Planning par médecin, Statuts masqué). Synthèse, contrôles des règles et couverture : réservés aux administrateurs (Admin → Statistiques, `renderStats`, bouton « Excel complet »). Choix du service : ne pas exposer les statistiques à l'équipe.

### Qui est posté ? / PDF de la semaine
Onglet « Qui est posté » : un jour, par poste (groupé par site) ou par personne, filtre texte. Onglet Général → « PDF de la semaine » (semaine choisie, ou semaine en cours) : 2 pages A4 paysage.

### RCP et astreintes
- `src/rcp.js` : `pdfMots` lit le texte des PDF (flux non compressés ou FlateDecode, opérateurs Tm/Td/Tj/TJ ; images ignorées), sans bibliothèque externe. Les fiches RCP du service sont des scans Canon avec texte reconnu : un mot par `Tm`, Helvetica WinAnsi.
- `lireRcp(mots, medecins, alias)` : titre « RCP <MOIS> <ANNÉE> », colonnes = mots de la ligne « SERVICE » (+ 2e ligne, ex. NEURO-/VASCULAIRE), horaires entre l'en-tête et la 1re date, lignes = dates de la colonne de gauche (OCR abîmé toléré : `jourRcp`), cases = initiales (`decouperInitiales`, séparateurs mal lus « I », « l », « ] ») ou noms après Mr/Mme/MT (associés via `alias`, puis le nom de la fiche médecin).
- Firestore `planning/rcp` : `{items: [{d, service, horaire, ini: []}], alias: {NOM: INI}, majLe}` (écriture admin, lecture équipe). À l'import, les RCP du même mois et des mêmes colonnes (service + horaire) sont remplacées ; plus de 70 jours : retirées.
- Affichage : bandeau `.rcpb` dans Mon planning (horaire du jour : `horaireRcp`, gère « 1er lundi / 3ème lundi ») ; Général → vue « RCP » ; Admin → carte « RCP du mois » (aperçu, noms à associer, suppression d'un mois).
- Onglet Astreintes (`renderAstr`) : notes « Astreinte : X » du planning publié, par mois. `astreintesConnues` : samedi et dimanche non renseignés = médecin du vendredi (astreinte du vendredi au dimanche).
- Test : `tests/test_rcp.py` (fiche PDF fabriquée, médecins fictifs).
- Générateur des RCP (`src/rcpgen.js`, bloc `#rcpGenCard` de l'outil Admin « RCP », mode « Générer ») : config Firestore `config/rcp` (tant qu'il n'existe pas : `RCP_DEFAUT`, RCP déduites des fiches d'octobre 2026 sans médecins) = `{rcps: [{id, service, horaire, jour (0 = lundi), semaines: [rangs 1-5 du jour dans le mois ; vide = toutes], mode: "nb"|"tous", nb, medecins}]}`. « tous » = tous les inscrits présents (séno). `rcpDepuisImport` déduit la liste des fiches importées. `genererRcp` : glouton chronologique sur 40 graines, score = compte par RCP ×4 + total + même jour + semaine précédente, historique 12 mois (`historiqueRcp`, les RCP « tous » hors total). Indisponibilités (`dispoRcp` dans online.html) : absence acceptée, statut OFF/ABS du brouillon ou du planning publié sur la demi-journée de début (< 13h = matin), affecté à un site autre que le principal ce jour-là (hors télétravail), sans planning : jour off A/B ; astreinte seulement pour une RCP qui commence à 17h ou après. Retouche (selects / pastilles), enregistrement dans `planning/rcp` (remplace le mois pour les mêmes service + horaire). Les RCP sont gardées 400 jours (équilibre). Test : `tests/test_rcp_generateur.py`.

### Générateur d'astreintes
- `src/astreintes.js` (fonctions pures) : `feriesFrance` (calcul de Pâques), `unitesAstreinte` (nuits du lundi au jeudi « S », ou « F » si férié ; week-end vendredi → dimanche « W » pour une seule personne ; férié un samedi ou un dimanche : rien de plus ; **vendredi férié** (usage du service, 4/11/2026) : un médecin fait jeudi soir + vendredi (unité « F » de 2 jours, `types` = S + F), un autre samedi + dimanche (week-end `court` : points W − S) ; `typesUnite`, `pointsUnite`), `genererAstreintes` (glouton puis recuit simulé ; strict : indisponibilités, écart minimum `ecart`, jamais le lundi après son week-end), `controlerAstreintes`, `bilanAstreintes` (compteurs + points, retouches comprises).
- **Équilibre puis points** (demande du 3/11/2026) : objectif 1 = chaque catégorie (semaine, week-end, férié) au prorata de la quotité, cibles corrigées par `historiqueAstreintes` sur 12 mois (poids forts `KCAT` pour W et F, faible pour S) ; objectif 2 = points (`astrPoints`, défaut nuit 1 / week-end 3 / férié 2, `config/astreintes.points`) : `(points − ciblePts)²` ; `ciblePts` = somme des cibles par catégorie sans plancher. Quand W ou F ne peuvent pas être équilibrés (indisponibilités, arrondis), les nuits de semaine compensent (un week-end de moins = 3 nuits de plus). Résultat : `points`, `ciblePts`, `pts`.
- Firestore : `config/astreintes` `{du, au, limite, finMs, participants: [{id, quotite}], ecart, points: {S, W, F}, ouvertLe}` (admin ; peut ne contenir que `{points, ecart}` si l'encadré est modifié avant l'ouverture : `astrCfg()` exige `du`) ; `astrIndispo/{ID}` `{ini, jours: [], majLe}` écrit par la personne elle-même tant que `finMs` n'est pas passé (règle `astrOuverte`), toujours par un admin. Internes : participants hors liste des médecins, saisis par l'admin.
- UI : onglet Astreintes → « Mes indisponibilités d'astreinte » (calendrier à toucher) puis la liste du mois (classeur, week-end sur une ligne, sinon notes du planning publié), puis la carte « Règles des astreintes » (`#astReglesCard`, `reglesAstrHtml(false)`, seulement si `config/astreintes` existe). Admin → RCP et astreintes → Astreintes : encadré « Règles des astreintes » (`#astrRegAdm`, `renderAstrReglesAdm`, points et écart minimum enregistrés dès qu'ils changent : `sauverReglesAstr` ; hors de la signature de `#astrAdm` pour ne pas effacer une saisie de participants), ouverture, participants, saisie pour quelqu'un, génération, tableau d'équité avec colonne Points (orange si écart ≥ 2 ; bandeau si les règles ont changé depuis la génération), retouches (contrôle en direct), enregistrement dans l'onglet Astreintes du classeur (une ligne par jour, période remplacée).
- Générateur hors ligne : mêmes règles, points saisis à côté de l'écart minimum (non enregistrés dans le classeur).
- Tests : `tests/test_astreintes.py` (dont compensation par les points et vendredi férié) ; règles : `tests/test_comptes.py` (doublure `peut_ecrire`).

### Abonnement calendrier (webcal)
Abonnement et import ponctuel se trouvent dans l'onglet **Calendrier** (`renderCal`), pas sur Mon planning.
- `outils/calendriers_abonnement.py`, lancé par le workflow **à chaque publication et toutes les heures** (cron `17 * * * *`) : lit `planning/publie` par l'API REST Firestore avec la clé de service (`FIREBASE_CLE` ; repli : clé API web, si les règles l'autorisent) et écrit `dist/cal/<jeton>.ics` par médecin.
- `jeton = HMAC-SHA256(code d'équipe, "cal:" + initiales)[:24]` ; la page calcule le même (`calToken`) pour afficher le bouton « S'abonner » (lien `webcal://…`), seulement si le fichier existe déjà.
- Le code d'équipe vient du **secret GitHub `CODE_EQUIPE`** (Settings → Secrets and variables → Actions). Sans secret, rien n'est produit ; aucune erreur de ce script ne bloque la publication du site (avertissement seulement).
- Mêmes UID d'événements que l'import ponctuel (`buildIcs`) : les deux doivent rester alignés (test `test_firebase.py`).
- GitHub désactive les tâches planifiées d'un dépôt public après 60 jours sans activité. Le job `veille` du workflow (cron `41 5 1,15 * *`) l'évite : si le dernier commit date de plus de 25 jours, il met à jour `.github/veille.txt` et le pousse (jeton GitHub, `contents: write` pour ce job seul ; un push fait avec ce jeton ne relance pas le workflow). Si malgré tout le workflow est en pause : onglet Actions → « Enable workflow ».
- Si le code d'équipe change, les adresses changent : chaque médecin doit se réabonner.

### Notifications (Web Push)
- Le téléphone s'abonne depuis l'onglet Calendrier (comptes uniquement ; iPhone : depuis l'icône de l'écran d'accueil, iOS 16.4+). Abonnement stocké dans `abonnements/{uid}_{n}` (règles : chacun les siens).
- Envoi par GitHub toutes les heures (`outils/notifications.py`, job `notifications`) : publication d'un planning ; rappels 3 jours avant et la veille d'une date limite, aux seuls médecins sans déclaration. Rien entre 20 h et 8 h (envoi le matin). État dans `espaces/{code}/config/notifications`.
- Clés VAPID dérivées de `FIREBASE_CLE` (aucun secret en plus) ; clé publique écrite dans `dist/notifications.json` à la publication. Chiffrement RFC 8291 / VAPID RFC 8292 codés avec `cryptography` seulement (pywebpush indisponible), vérifiés par `tests/test_notifications.py`.

### Application installable et hors connexion
Rappel « écran d'accueil » (`installOverlay`, `maybeInstallPrompt`) : sur iPhone / Android seulement, jamais si le site est ouvert depuis l'icône (`display-mode: standalone`). « C'est fait » le masque définitivement sur ce navigateur ; « Plus tard » pendant 3 jours (clé locale `planning-radio-installation`). Marche à suivre accessible aussi depuis l'onglet Calendrier.
- Nom sur l'écran d'accueil : « Planning radio ». Icône : calendrier blanc sur fond bleu #1f3864.
- `sw.js` : page et icônes en « réseau d'abord, copie locale sinon » ; bibliothèque Firebase (URL versionnée) en « copie locale d'abord ». Version du cache = empreinte des pages construites (chaque déploiement invalide l'ancien cache). Activé sur https et localhost uniquement.
- Données : cache local Firestore (`persistentLocalCache`, multi-onglets) → le dernier planning consulté reste lisible sans réseau.
- Au démarrage, un code d'équipe déjà mémorisé n'est pas revérifié (ouverture hors connexion) ; un refus d'accès ultérieur l'efface (`forgetCode`).
- Hors connexion, toutes les écritures sont bloquées avec un message (`needOnline`) ; bandeau « Hors connexion ».

### Le moteur (`engine.js`)
- Variables : `a[médecin][créneau] = poste | -1`. Créneau = jour ouvré × {M, AM}.
- **Contraintes dures** (`hardOK` + filtrage des choix) :
  - compétence requise (onglet Médecins) ;
  - pas d'affectation si OFF, ABS ou INDISPO ;
  - un seul poste par demi-journée ;
  - un seul site par jour (paramètre) ;
  - maximum de jours hors site principal par semaine ;
  - scanner interventionnel : un référent au plus 1 vacation par semaine, 2 si l'autre référent est absent ;
  - affectations imposées fixées ;
  - postes fermés sur une période (onglet Fermetures) ;
  - télétravail : un jour de télétravail ne se mélange pas avec une présence sur site, maximum de jours par semaine et de médecins par jour (paramètres, `ttDayN`). Le coût `ttShort` porte sur toute la période et croît avec le nombre de semaines sans télétravail, pour répartir équitablement.
- **Télétravail** : chaque poste « Télétravail possible » a un jumeau `<CODE>-TT` (site virtuel `TT_SITE` = « Télétravail »), créé par `readParams`. Le jumeau partage les compteurs et la couverture du poste d'origine (`pBase`, `cnt`/`occ` rangés sous l'origine) ; il ne compte pas comme déplacement (`pRemote`). Médecin : colonne Télétravail = Oui (n'importe quel jour), Non / vide (jamais) ou « Jeu AM » (seulement ces demi-journées). Dans la même case, facultatif (29/11/2026, revu le 30/11) : codes de postes (« Jeu AM ; SCAN ») = télétravail **habituel** seulement sur ces postes (`ttPostes`) ; « IRMB si couvert » = **télétravail en appoint** sur ce poste (`ttApp`, Set ou "*" ; `ttLibre` = appoint présent), n'importe quel jour ; les deux se combinent (« Jeu AM ; SCAN ; IRMB si couvert »). Ancienne écriture « Oui ; IRMB ; si couvert » (mot seul) = tout en appoint sur les postes cités. Jumeaux créés pour les postes habituels et d'appoint seulement. `ttAppSeul[d][s]` = jumeaux permis seulement en appoint, `ttHab(d, s, p)` = télétravail habituel. L'appoint : pas de jour visé (`ttPossible`, `ttShort`, `ttHalf` et `ttDays` ne comptent que l'habituel), hors du maximum par jour (`ttDayN` via `isHabTTDay`) et par semaine, coût `W.ttLibre` (3000) par place manquante (`need`) de ses postes « Préféré » sur site (à défaut, tous ses postes sur site) les jours de télétravail en appoint seul (`libreCost`, `libV`, `ttLibreOfPost` dans `applyMove`) ; alerte dans `checks()`. **Télétravail fixe** : demi-journées toutes le même jour de la semaine (« Jeu AM ») = imposé ce jour-là dès qu'un jumeau habituel est possible (choix restreints : la demi-journée fixe en télétravail habituel, l'autre en télétravail ou libre), place réservée dans le maximum par jour (`ttFixeJour`, `hardOK`) ; alerte « télétravail fixe … non tenu ». Fiche médecin : sélecteur habituel (`#mTT`, « Non (pas de télétravail habituel) »), puces `#mTTp` (postes habituels), puces `#mTTapp` (appoint, toujours visibles s'il existe des postes à distance). Poste en « Journée entière » (ex. IRM de Blaye) : `W.journee` vaut aussi pour son jumeau. Test : `tests/test_teletravail_appoint.py`. Sans colonne Télétravail : aucun jumeau, fonctionnement inchangé. Côté site, le jumeau est un poste ordinaire du planning publié (site « Télétravail », pastille bleue).
- **Objectif** (à minimiser, poids `W` en tête de fichier) :
  - couverture des postes pondérée par la priorité (`wPrio`), avec un niveau « jusqu'au minimum » et un niveau « au-delà » ;
  - bonus pour un poste « Préféré » ;
  - pénalités : scanner interventionnel sous le minimum hebdomadaire, référent sans sa vacation, médecin sans déplacement hors site principal dans la semaine, déplacements au-delà de la cible, médecin autorisé sans son jour de télétravail (`ttShort`), jour de télétravail à moitié vide (`ttHalf`) ;
  - équilibrage convexe par groupe de modalité, normalisé par la disponibilité.
- La classe `State` maintient l'objectif **de façon incrémentale**. Tout nouveau terme doit avoir sa fonction de coût, sa mise à jour dans `applyMove` et son initialisation dans `recompute`.
- **Ajouter une règle** :
  1. de préférence, la rendre paramétrable dans le classeur : colonne ou onglet lu dans `readParams`, ajouté aussi dans `outils/creer_parametres_exemple.py` ;
  2. dure → `hardOK` ; souple → terme de coût ;
  3. la vérifier dans `checks()`, qui produit les niveaux Erreur, Alerte ou Info affichés à l'administrateur et dans l'onglet Contrôles de l'Excel ;
  4. écrire un test.
  
  Un classeur ancien, sans la nouvelle colonne, doit continuer à fonctionner, avec une valeur par défaut.

### Règles du service (octobre 2026) — onglets et colonnes facultatifs
- **Postes, ouverture** : `X` = chaque semaine, `A` / `B` = semaines A ou B seulement (`opensWeek`, appliqué dans `buildProblem` via `weekType`). Éditeur : sélecteur « chaque semaine / semaine A / semaine B » au-dessus des puces (`chips cycle`, `data-mode-for`).
- **Postes, « Télétravail possible » = Toujours** : poste lu à distance uniquement (`remoteOnly` → `ttOnly` : seul le jumeau `-TT` est proposé, la couverture reste comptée sur le poste).
- **Postes, colonne « Matin + après-midi »** : `Interdit` (contrainte dure dans `hardOK`, même poste d'origine), `Éviter` (`W.eviter`), `Journée entière` (`W.journee`, coût `splitCost` par médecin et par jour).
- **Onglet « Vacations spécialisées »** : Nom | Postes | Créneaux | Médecins habilités | Minimum par semaine (vide = obligatoire à chaque créneau, 0 = souhaitée) | Si présents. Une instance par semaine (`pr.vacs`, `slotVac`) ; coût `vacCost` = `W.vacMiss` × manque − `W.vacBonus` × couvertes. Seuls les postes listés comptent (pas leur jumeau télétravail).
- **Onglet « Préférences »** : Médecin | Type (Poste / Libre) | Poste ou site | Jours. Poste : au moins un des créneaux sur ce poste/site dans la semaine (`W.habit`) ; Libre : au moins une des demi-journées libre (`W.libre`, assez fort pour fermer un poste de priorité ≥ 5).
- **Onglet « Astreintes »** (Date | Médecin, recopié de l'outil d'astreinte) : note « Astreinte : XX » + préférence IRM 1 l'après-midi (`W.astreinte`) ; pour les référents du scanner interventionnel, un poste du groupe Interventionnel convient aussi.
- **Import d'un fichier d'astreintes** (Admin → Règles et postes → Astreintes → « Importer un fichier Excel ») : `astreintesDepuisClasseur` (`export.js`) lit un export Lifen ou tout tableau : date + médecin(s) sur une ligne, ou grille (ligne d'en-tête de dates, médecins en dessous). Médecins reconnus par initiales, « Dr XX » ou nom de la fiche ; textes non reconnus signalés. Les astreintes existantes sur la période importée sont remplacées.
- **Onglet « Notes »** (Texte | Quand | Demi-journée) : « 1er mardi », « 3e jeudi », « dernier vendredi », « chaque lundi » ou une date → `pr.notes` → champ facultatif `notes` du planning publié, affiché dans Général, Mon planning et l'Excel (colonne Jour de la ligne après-midi).
- **Paramètres « Binôme : jamais absents le même jour »** (2 initiales) et **« Binôme : jour de repos de repli »** : dans `buildProblem`, si l'un est absent le jour de repos de l'autre, ce repos passe au jour de repli de la semaine (`pr.infos`) ; alerte si les deux sont absents un autre jour ; demande d'absence chevauchant celle de l'autre refusée côté page aux non-administrateurs.

### Classeur de paramètres (format lu par `readParams`)
Admin → Règles et postes : onglets Paramètres, Postes, Sites, Fermetures, Imposées, Fériés modifiables dans le site (`REGLES`, `ONGLETS`, `regRegles`, `regListe`, `regFiche`). Dates et heures écrites en texte « JJ/MM/AAAA » / « HH:MM » (lues par `asDay` / `asMinutes`). Onglet absent (ex. Fermetures) : créé par `addSheet` (`zip.js`).
Admin → Médecins : la fiche de chaque médecin se modifie dans le site (`renderMedecins`, `medOuvrir`, `medEcrire`). L'onglet Médecins du classeur est réécrit avec `rewriteSheet` (`zip.js`), qui conserve le reste du classeur (styles, listes déroulantes, autres onglets) ; colonnes manquantes (nouveaux postes, Télétravail) ajoutées à la fin.
Onglets :
- **Paramètres** : clé / valeur à partir de la ligne 5 ;
- **Sites** : horaires M / AM ;
- **Postes** : code, libellé, site, groupe, nombre souhaité et minimum, priorités, X par demi-journée « Lun M » … « Ven AM », puis (facultatif) « Télétravail possible » (Oui) ;
- **Médecins** : initiales, quotité, off semaine A / B, indisponibilités fixes « Jeu M », actif, puis une colonne par code poste (Oui / Préféré), puis (facultatif) « Télétravail » ;
- **Absences** ;
- **Imposées** ;
- **Fermetures** (facultatif) : code poste, du, au, période, motif ;
- **Fériés**.

Les colonnes sont repérées par leur en-tête (sauf les 9 premières des onglets Postes et Médecins, à position fixe).

En-têtes en ligne 4, données à partir de la ligne 5. Semaines A / B : alternance calculée depuis le « Lundi de référence semaine A ».

### Données en ligne (Firestore, sous `espaces/{codeEquipe}/`)
- `config/parametres` : `{nom, majLe, par, xlsx (base64)}`. Écriture réservée à l'admin.
- `planning/publie` : planning publié (format décrit en tête de `online_core.js`). Écriture admin. Taille < 1 Mo, pas de tableaux imbriqués, pas de `undefined`.
- `indispos/{id}` : `{ini, d1, d2, periode, motif, creeLe, statut?, decidePar?, decideLe?, refus?}`. **Demande à valider** : un médecin crée avec `statut: "attente"` ; seul un administrateur passe à `acceptee` / `refusee` (règle `update`). Sans statut (anciennes) = acceptée (`statutInd`). Seules les acceptées entrent dans la génération (`onlineAbs`) ; notifications : décision → médecin, nouvelle demande → administrateurs. Création et suppression par l'équipe, champs validés par les règles, **uniquement sur une période ouverte** (voir ci-dessous) ; les administrateurs ne sont pas limités.
- `config/saisie` : `{clotures: [{du, au, limite, finMs}], trous: [{du, au}], majLe}`. Dates limites de dépôt définies par l'admin (5 au plus, `MAX_CLOTURES`). `finMs` = fin de la journée `limite`, heure de Paris (`parisEndOfDayMs`).

### Verrouillage de la saisie des absences
Une absence [d1, d2] est refusée aux médecins si `d1 <= planning publié.end`, ou si elle touche une période dont la date limite de dépôt est passée (`lockReason` dans `online_core.js`). Une **nouvelle** demande doit en plus tomber dans une période de dépôt, ou après la fin de la dernière : les jours non couverts avant cette fin sont les « trous » (`trousSaisie`, enregistrés dans `config/saisie.trous` à chaque modification par l'admin, et complétés automatiquement à l'ouverture du site par un admin ; règle Firestore `nouvelle` / `horsTrous`). La suppression d'une demande existante ne dépend pas des trous. Ce contrôle est fait **deux fois** : dans la page (message clair) et dans les règles Firestore (fonction `ouvert`), qui font foi. Toute évolution de cette logique doit modifier les deux, ainsi que la doublures de `tests/test_firebase.py` et `tests/test_comptes.py` (fonctions `ouvert` et `hors_trous`).
- Dates stockées en **numéro de jour** (jours depuis le 01/01/1970, UTC). Excel : numéro + 25569.


### Admin en rubriques (novembre 2026, remplace les cartes repliables)
- 6 rubriques (`ADM_SECTIONS`) : Accueil · Planning · Absences et congés · RCP et astreintes · Équipe et règles · Suivi et sécurité. Barre `#admNav` : téléphone = 6 icônes collées sous l'en-tête ; ordinateur (≥ 1000 px) = menu à gauche avec une ligne d'état par rubrique (`etatsRubriques`). Pastilles : nombre rouge = action (demandes, comptes, conflits), point orange = à prévoir.
- **Un outil à la fois** : `ADM_OUTILS` (rubrique → cartes), pastilles `#admOutils` ; `admSection(sec)` masque les autres cartes (classe `horsec`). Rubrique et outil retenus (`planning-radio-admsec`, `planning-radio-admoutil`). `allerCarte(id)` accepte une carte ou un bloc intérieur (`genCard`, `rcpGenCard`, `rcpModif`…), ouvre la rubrique et l'outil, fait défiler sous l'en-tête. Tests : `window.__PLIS_TOUT = true` (`commun.chromium`) affiche tous les outils à la fois (`toutVoir`) ; `tests/test_rubriques.py` teste le vrai fonctionnement.
- **Accueil** (`#accueilCard`, `renderAccueil`) : « Préparer <mois suivant> » en étapes avec progression — dépôt des absences, demandes (acceptées ou refusées directement : `decider(id, ok, $("accMsg"))`), planning du mois (« Générer » préremplit le mois), RCP du mois, astreintes **seulement à l'approche de la fin de la période saisie** (`etatAstreintes` : saisie ouverte, close non générée, aucune, ou fin dans moins de 60 jours ; elles se font deux fois par an). Puis « À surveiller » (`#todoCard`, `todoItems` sans les lignes marquées étape) et 4 raccourcis.
- **Planning du mois** : une seule carte `#draftCard` — sans brouillon : bloc « Nouveau planning » (`#genCard`) + « Planning publié » (modifier, importer, revenir à la publication précédente) ; avec brouillon : publication et retouches (`#draftBody`). Messages dans `#gMsg` en tête de carte.
- **RCP** : une seule carte `#rcpCard`, 3 modes (`S.rcpMode`, `majRcpMode`) : « Importer » (`#rcpImport`), « Générer » (`#rcpGenCard`, liste des RCP et inscrits dans `#rcpgCfg`), « Modifier » (`#rcpModif`). Par défaut : Générer si le mois suivant n'a pas de RCP, sinon Modifier.
- Aide : chaque carte a une phrase courte (`.sub`) ; le détail est dans `p.aide`, affiché par le bouton « ? » ajouté au titre (`initAide`).
- « Se déconnecter » : dans ⚙ Réglages (carte `#compteCard`, `#logoutBtn`) ; compte individuel → `logout()`, sinon `S.store.signOut()` puis retour à la connexion admin. « Mise en ligne » (`#setupCard`) seulement en démonstration.

### Outils de l'administrateur (octobre 2026)
- **Récapitulatif avant publication** (`#pubOverlay`, `preparerPublication`, `recapHtml`) puis `ecrirePublication(doc, ch, nouveaux, action, extra)` : copie d'abord la version publiée dans `PATHS.precedent()`. **Annuler la dernière publication** (`#undoPub`) échange publié et précédent (`publication.retour = true`). Le précédent est lisible par les membres : seuls les admins le surveillent (`S.precWatch`, remis à zéro dans `leaveSpace`).
- **Cadenas** : `draft.verrous[caseKey]` (bouton `#caseVerrou` dans la fiche case, classe `lock`). **Régénérer une semaine** (`#regenSem`, `#regenBtn`) : `forceesVerrous` → `problemFor(start, end, forcees)` → `fusionnerBrouillon`. `preparerPublication` retire `verrous`.
- **Équilibre pendant les retouches** (`#eqDetails`, `equilibreBrouillon`, `renderEquilibre`) : attendu par groupe au prorata de la dispo des médecins compétents ; signalé si écart ≥ max(2, 35 %).
- **Calendrier des absences de l'équipe** (`#absCalCard`, `renderAbsCal`, seuil `#acSeuil` en localStorage `planning-radio-seuil-abs`) ; `chevauchements(x)` affiché sur les demandes en attente.
- **Absence imprévue** (`#impCard`, `casesDe`, `remplacants`, `validerImprevu`) : un remplaçant peut être pris sur un poste de priorité moindre (qui devient découvert) ; écrit via `ecrirePublication(…, "Absence imprévue", {imprevu})` et enregistre l'absence acceptée.
- **Modifier les RCP enregistrées** (`#rcpEdit`, `ouvrirRcpEdition`, `enregistrerRcpEdition`), y compris importées ; lien `#rcpModifGen` dans Général → RCP.
- **Médecins : dépôt au calendrier** (`#indCal`, `renderIndCal`, `plagesSelection`, `deposerAbsence`) : 2 mois avec flèches, chiffre = collègues déjà absents ; les jours touchés sont regroupés en plages (un week-end ne coupe pas). Mode « Dates » conservé (`indMode()`, localStorage `planning-radio-indmode`) ; les tests forcent `window.__INDMODE = "dates"` (`commun.py`).
- Pas d'échanges de vacations entre médecins : refusé par le service.

## État et limites connues
- Le moteur est heuristique (recuit simulé) : il se situe à environ 0,05 % de l'optimum exact sur octobre 2026 (données réelles, vérifié avec un solveur exact).
- Capacité insuffisante à ce jour. Avec les priorités actuelles, ferment d'abord l'échographie 2, puis l'IRM 2 (ostéo-articulaire), puis la mammographie de Blaye. C'est un choix du service, réglable via les priorités du classeur.
- Calendriers iPhone : abonnement (mise à jour automatique, délai = passage horaire de GitHub + fréquence de rafraîchissement du téléphone) ou import ponctuel d'un .ics.
- Avec les comptes (transition désactivée), chacun ne peut créer ou supprimer que ses propres absences. En transition, l'accès par code d'équipe garde l'ancien fonctionnement (code partagé).
- Fonctions ajoutées depuis la première version : comptes individuels validés par l'admin, « Qui est posté ? », PDF de la semaine, relance des dates limites ; abonnement calendrier mis à jour automatiquement ; application installable « Planning radio » avec ouverture hors connexion ; verrouillage des absences (période publiée + dates limites de dépôt), bouton « Télécharger en Excel » du planning publié dans l'onglet Général (tous les médecins).
- Import du planning « fait à la main » du service (même bouton) : `estPlanningManuel` / `draftFromManuel` (`online_core.js`) — un onglet par semaine « DU 2 NOVEMBRE AU 6 NOVEMBRE », lignes reconnues par `MANUEL_LIGNES`, cellules fusionnées (`getFusion` dans `zip.js`), « * » = télétravail, Blaye 1er nom mammo / 2e radio-écho, salle du jeudi matin = ARTH si la salle est fermée, absences « (mat) », astreintes et notes en notes, noms longs non reconnus (internes) ignorés et signalés. Testé par `tests/test_import_manuel.py` (médecins fictifs).
- Import d'un planning Excel (Admin → « Importer un planning Excel ») : fichier produit par le bouton Excel du site, éventuellement retouché (`draftFromPlanningXlsx` dans `export.js`). Les postes et horaires viennent de l'onglet Config du fichier : un planning peut contenir des postes absents des paramètres actuels.
- Internes : pas encore gérés (le service les ajoutera peut-être). Les départs et arrivées de médecins se font dans le classeur (onglet Médecins).
- Pistes envisagées : onglet « Quotas » générique (min / max par médecin, poste et période). **Échanges de vacations : refusés par le service, ne pas les ajouter.**

### Confidentialité des absences (octobre 2026)
- Accès par code seul retiré du site : règle `codeSeul` vraie seulement si `config/acces.codeSeul == true` (plus d'interrupteur). Le lien « Accès provisoire » n'apparaît que pour les tests (`window.__CODE_SEUL`).
- Motif d'absence rangé à part : `motifs/{idAbsence}` `{ini, uid, motif}`, lisible par l'auteur et les admins seulement ; le document `indispos` porte `motif: ""` (exigé par les règles pour une demande de médecin). Les anciens motifs sont déplacés une fois par un admin connecté (`migrerMotifs`). Notification « nouvelle demande » sans le motif.

### Retouches, journal, archives, sauvegarde (octobre 2026)
- Retouches du brouillon : `ouvrirCase(k)` (fenêtre `#caseOverlay`) : médecins disponibles / déjà placés ailleurs (déplacés) / grisés (statut, absence acceptée, sans compétence) ; échanger ; vider ; saisie libre (télétravail « CD* »). Glisser-déposer des initiales (`.dz`) seulement si `matchMedia("(pointer: fine)")` (`GLISSER`) : déposer sur une case = déplacer, sur un médecin = échanger. `S.annuler` (50 états) + bouton `#undoBtn`.
- Republication : `changementsPublies(ancien, nouveau)` → `publie.publication = {le, nouveauxJours, modifs: {INI: ["jour_M"…]}}` ; `publie.modifs` (`fusionnerModifs`, 10 jours) → badge « modifié » dans Mon planning ; `notifications.py` envoie « Votre planning a changé » aux seuls concernés, et « Planning publié » aux autres seulement s'il y a de nouveaux jours.
- Journal : collection racine `journal` (création/lecture admin, pas de modification, effacement après 400 jours) ; `journaliser(action, détail)` après chaque action d'administration ; carte « Journal des modifications ».
- Archives : `espaces/{code}/archives/AAAA-MM` (`extraireMois`) écrites à chaque publication, rattrapées par `archiverManquants` ; statistiques sur `planningComplet()` (archives + publié, `assemblerPlannings`). Le planning publié reste limité à ~70 jours.
- Sauvegarde : carte « Sauvegarde » → zip (sauvegarde.json, classeur de paramètres, plannings_par_mois.xlsx) ; `config/sauvegarde.derniere` ; rappel push aux administrateurs après 90 jours (au plus une fois par semaine, `planifier(..., sauvegarde=)`).
- Générateur hors ligne (`app.html`, section 5) : astreintes avec le même moteur (`astreintes.js`, aussi `calendrierHtml`, `lireJoursTexte` / `ecrireJoursTexte`). Indisponibilités dans l'onglet facultatif « Indisponibilités astreinte » (Médecin | Quotité | Participe | Indisponibilités « 08/01/2027-10/01/2027 ; 20/01/2027 »), saisissables au calendrier ; résultat dans l'onglet « Astreintes » ; le classeur mis à jour est téléchargé et rechargé. Test : `tests/test_hors_ligne_astreintes.py`.

### Off travaillés (statistiques, 31/10/2026)
- `offTravDetectes(pub, ini, jours)` : jour off théorique (`estMonOff`, offA/offB) avec au moins une vacation (0,5 par demi-journée), par semaine ; compensé automatiquement par une journée entièrement libre de la même semaine (aucune vacation, statut OFF ou vide, pas d'absence), dans l'ordre des dates.
- Liste modifiable (Admin → Statistiques, `#otDetails`, `renderOffTrav`) : « Ne pas compter » / « Compter » / « Auto » sur les lignes détectées, ajout à la main (médecin, date, journée ou demi-journée, note), suppression. Firestore `config/offtrav` `{etats: {"INI_jour": "compte"|"non"}, ajouts: [{ini, d, n, note}], majLe}` (écriture admin, règle générique de l'espace). Colonne « Off travaillés (j) » du tableau et de l'Excel des statistiques. Test : `tests/test_import_manuel.py`.

### Compteurs de congés (octobre 2026)
- `src/conges.js` : `typeConge(motif)` (CA, RTT, FORM ; congrès / récupération / autre non décomptés), `decompteConges(abs, doc, an, feries, refA, rttDispo)` : jours ouvrés hors fériés, demi-journée 0,5 ; règle du service pour CA et RTT : un jour off (offA/offB selon semaine A/B) décompté par semaine où des jours sont posés (semaine entière = 5, 1 jour + off = 2), y compris temps partiel (un seul off) ; pas d'off si la semaine ne compte qu'une demi-journée. Si `rttDispo` est donné (droit + report − déjà pris), CA et RTT sont un seul ensemble et les RTT sont consommés en premier, dans l'ordre des dates (demande de l'utilisateur). `droitsConges` : défauts 25 / 20 / 4 au prorata de la quotité (demi-journée près), sinon valeurs fixées par médecin ; `report*` et `aj*` (jours pris hors du site).
- Firestore `config/conges` : `{defauts: {CA, RTT, FORM}, annees: {"2026": {INI: {CA, RTT, FORM, reportCA…, ajCA…}}}}` (admin). Année civile.
- UI (administrateurs ; la carte « Mes congés » est aussi montrée aux autres médecins si l'admin coche « Montrer à chaque médecin ses jours restants » = `config/conges.visibleMedecins` ; le décompte `#indCout` reste réservé aux admins) : carte « Mes congés » (onglet Absences, année au choix), décompte annoncé sous le formulaire (`#indCout`), carte Admin « Compteurs de congés » (tableau, droits par défaut, modification par médecin). Le motif d'absence propose « Congés annuels (CA) », « RTT », « Formation ». Test : `tests/test_conges.py`.
- Ordinateur (≥ 1000 px) : `.wrap` sans largeur maximale, `table.pl` en `table-layout: fixed` sur 100 % (sans défilement latéral). Choix de période : `htmlSemaines` / `choixSemaine` (menu du mois + onglets des semaines) dans Général et dans le brouillon Admin.

### Ordinateur (≥ 1000 px) : toute la largeur
- Mon planning : semaines côte à côte (`.semgrid`, colonnes de 400 px min). Qui est posté : un tableau par site côte à côte (`.quigrid`), « par personne » coupé en trois tableaux. Astreintes : calendrier du mois (`astCalendrier`, `.astcal`) à la place de la liste (`.astliste`, gardée sur téléphone). Absences : deux colonnes (`#teamIndCard` à droite). Mon planning : samedi et dimanche ajoutés quand il y a une astreinte (la sienne partout ; celle des autres `.wehors`, ordinateur seulement). Seul l'onglet Calendrier reste limité à 900 px.

### Design (refonte du 17 octobre 2026)
- Version précédente conservée sur la branche `design-2026-10-17` (pour revenir en arrière : remettre `src/online.html` de cette branche, en gardant les fonctions ajoutées depuis).
- Couche CSS « Design 2026 » en fin de `<style>` de `online.html` (surcharge, pas de règle métier touchée). Couleurs à sens fixe : site (`--site0..2`, `--site-tt`), repos gris (`--off`), astreinte ambre (`--astr`, `--astr-bg`), RCP framboise (`--rcp`, `--rcp-bg`), poste fermé rouge (`--closed-*`), événement indigo (`--evt`, `--evt-bg`).
- Téléphone (< 1000 px) : barre d'onglets en bas (`nav.tabs` en `position: fixed`, icônes SVG `.ti`, libellé court `.ts`, libellé complet `.tl` gardé pour l'accessibilité). Ordinateur : onglets en haut avec icône. Contrôles segmentés façon iOS, champs sur fond `--panel-2`, bandeaux à filet coloré.
- Qui est posté → « Par personne » (30/10/2026) : liste `.qpgrid` (3 colonnes sur ordinateur), une ligne `.qp` par médecin : présents, puis les autres (sans poste, repos, absents), ordre alphabétique dans chaque groupe : pastille d'initiales `.qav` et vacations `.qpc` colorées par site (`q-r0/r1/r2/tt`, repos `q-off`, absent `q-abs`, indisponible `q-ind`, sans poste `q-vide`), matin = après-midi fusionnés ; résumé du jour `.qpsums` (nombre par site / repos / absents).
- Qui est posté → « Par poste » (7/11/2026, harmonisé avec « par personne ») : résumé du jour `.qpsums` (postes par site, fermés), un tableau `table.qpt` par site (`.qptgrid`, 3 colonnes sur ordinateur), nom du poste teinté de la couleur du site (`td.qpn`), médecins en pastilles `.qin` (couleur du site, télétravail bleu, la mienne entourée `.moi`), `.qfe` fermé ; postes qui n'ouvrent pas ce jour-là retirés.
- Qui est posté (téléphone) : tout tient sur un écran — libellés courts sans le nom du site (`sansSite`), matin = après-midi fusionnés (`td.jr`), en-tête de site en `caption.sitecap`, en-têtes de colonnes une seule fois. Par poste (7/11/2026) : le nom du site est dans la 1re case d'en-tête (`th.qsite`, plus de `caption`), lignes resserrées sous 1000 px (pastilles `.qin` 20 px) : les trois sites tiennent sur un écran d'iPhone sans défiler. Attention : `.wrap` écrase le padding de `main`, d'où `main.wrap { padding-bottom }` (sinon la fin de page passe sous la barre d'onglets).
- Planning général, vue Semaine (17/11/2026) : matin sur fond jaune pâle (`.hmat`, `--c-mat`), après-midi sur fond bleu pâle (`.hapm`, `--c-apm`), légende `.lgm` / `.lga` ; téléphone : même équipe toute la journée = case `td.jr` moitié jaune, moitié bleue (règle à forte spécificité, après les règles de base).
- Planning général (téléphone, vue Semaine) : une semaine sur un écran — PDF / Excel en petits boutons en haut à droite (`.genexp`, dans `.genctl`), vues en contrôle segmenté pleine largeur, mois + onglets de semaines sur une ligne, matin = après-midi fusionnés (`td.jr`, la copie `.dup` réapparaît sur ordinateur), légende dans l'en-tête. Ordinateur : disposition d'avant (demande de l'utilisateur).
- Général → RCP (téléphone) : `rcpCompact` (`.rcpc`), une ligne par jour, RCP en pastilles (`.rp`, la mienne `.mien`) ; ordinateur : grille du mois `rcpGrille` (`table.rcpt.rcpmat`, une ligne par jour, une colonne par RCP comme la fiche du service, `.rcpfull`).
- Astreintes (téléphone) : calendrier compact du mois (`.astcal`) à la place de la liste `.astliste` (gardée dans la page, cachée).
- Absences (téléphone) : « Mes congés » en bandeau compact (jours restants seulement, sans explication), formulaire resserré (sous-titre masqué, Du/Au côte à côte, bouton pleine largeur) pour voir le dépôt d'un coup d'œil.
- Mon planning (30/10/2026) : toutes les semaines publiées à la suite, tous mois confondus, intertitre `.moissep` par mois ; l'en-tête `.monhead` reste collé en haut et son menu `#monMois` suit le défilement (`brancherMoisMon`, `S.monSuivre`) ; le choisir fait défiler jusqu'au mois (en bas de page, le mois choisi est gardé : `S.monChoix`). Jours fériés de la période publiée affichés (`.day.ferie`, `feriesPeriode`), non comptés comme jours de travail. Jour off habituel (offA/offB du classeur, `estMonOff`) où le médecin est affecté : toute la case en jaune (`.day.offtrav`, bandeau « Jour off travaillé »).
- Mon planning : date teintée de la couleur du site, repos en pointillés, aujourd'hui = anneau couleur du thème ; règles préfixées `#vMon` (sinon battues par les anciennes).
