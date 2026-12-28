# AGENTS.md — Consignes pour Codex et relais entre assistants

Planning d'un service de radiologie : https://radiolibourne.github.io/planning/
Claude Code et Codex (ChatGPT) travaillent sur ce dépôt à tour de rôle. Ce fichier donne l'essentiel, puis l'état des travaux.

**Avant toute modification, lire `CLAUDE.md` en entier** (environ 57 Ko, en plusieurs fois). C'est la référence pour les règles, l'architecture et les choix du service. Si les deux fichiers se contredisent, `CLAUDE.md` l'emporte.

## Avec qui
Ayoub, radiologue, administrateur du planning. Il n'est pas développeur et lit souvent sur son téléphone : lui répondre en français, court, sans jargon, en disant ce qui change pour les médecins. Ne jamais lui demander d'écrire du code.
Pour un changement d'apparence, lui montrer d'abord des images, avec des données fictives.

## Règles absolues (détail dans `CLAUDE.md`)
1. **Dépôt public : aucune donnée réelle.** Ni nom, ni initiales, ni classeur, ni capture d'écran du service, que ce soit dans le code, les tests, les exemples, les messages de commit ou les pull requests. Médecins fictifs : DA, DB, IA, IB, SA, SB, SC, OA, OB, OC, SD.
2. **Aucun secret, ni dans le dépôt ni dans la conversation** : code d'équipe, UID administrateurs, clé de service Firebase, mots de passe. Ils restent dans les secrets GitHub et la console Firebase. Ne pas les demander à Ayoub.
3. **Tous les tests passent** avant d'envoyer sur `main`. Toute nouvelle fonction a son test.
4. **Les données déjà en ligne restent lisibles** : ajouter des champs facultatifs, ne rien renommer ni supprimer.
5. Chemin ou champ Firestore modifié : mettre à jour `firestoreRules()` (`src/online_core.js`) et les faux serveurs de `tests/test_firebase.py` et `tests/test_comptes.py`.
6. Interface en français, pensée d'abord pour l'iPhone, sans défilement horizontal.
7. Pas d'échange de vacations entre médecins : refusé par le service.

## Travailler à deux
- **Au début** : `git pull`, puis lire « Où on en est » (plus bas) et `git log -15`.
- **Travail de plus d'une séance** : l'annoncer dans « En cours » (assistant, date, sujet, branche) et l'envoyer tout de suite. Si l'autre assistant a déjà annoncé un travail sur les mêmes fichiers, prévenir Ayoub avant de commencer.
- **À la fin, dans le même commit** : une ligne dans « Derniers travaux » (date, assistant, ce qui change), et « En cours » remis à jour. Si une règle ou un choix du service change, le noter dans `CLAUDE.md`.
- **Un envoi sur `main` met le site en ligne** pour toute l'équipe et republie les règles Firestore. N'y envoyer que ce qu'Ayoub a demandé.
- Ne pas défaire le travail de l'autre assistant sans l'accord d'Ayoub. Jamais de `git push --force` sur `main`.
- Changement de texte seulement (README, AGENTS.md) : mettre `[skip ci]` dans le message de commit, pour ne pas relancer les tests et la publication.
- Garder ce fichier court (Codex s'arrête à 32 Ko) : 10 lignes au plus dans « Derniers travaux ».

## Commandes
```bash
pip install -r outils/requirements.txt && python -m playwright install chromium webkit   # une fois
python outils/construire.py             # construit dist/ (non commité, ne pas le modifier à la main)
python tests/lancer_tests.py            # construit, puis lance les tests (environ 5 min)
python tests/test_interface_premium.py  # à lancer en plus : interface Moderne et retour Classique
bash tests/emulateur/run.sh             # si les règles Firestore changent (demande Java et le réseau)
```
- Ne pas lancer `construire.py` pendant les tests : ils lisent `dist/`.
- Pour un test seul : `construire.py`, puis `tests/test_demo.py` si c'est `test_firebase.py`, `test_comptes.py` ou `test_hors_connexion.py` (il prépare la page qu'ils utilisent).

## Où on en est
**En cours** : rien.

**À l'essai, visible par les administrateurs seulement**
- Page Général en un seul tableau, à la place de Postes et Général. C'est Ayoub qui l'activera pour l'équipe (Admin → Accueil → Apparence commune de l'application → Page Général). D'ici là, garder les anciennes pages dans le code.

**Brouillons à ne pas fusionner sans l'accord d'Ayoub**
- PR 1 (audit de décembre) : ses corrections sans migration ont été reprises, complétées et mises en ligne le 27/12 (`193878f`). Restent dans la PR 1, à décider avec Ayoub : confidentialité renforcée (paramètres et congés lus par chacun pour soi seulement), calendrier par un service privé, outil de restauration d'une sauvegarde. Ne pas la fusionner telle quelle : elle retire les abonnements calendrier actuels et ignore `config/apparence`.
- PR 2 (refonte Premium) : cette interface a été mise en ligne à part, puis remplacée par Moderne. Sans doute à fermer, à confirmer avec Ayoub.

**À savoir**
- `tests/test_general.py`, ligne « 375 px, poste : un seul écran » : échoue par moments (planning tiré au hasard), déjà avant l'audit. Relancer avant de chercher une panne ; à stabiliser.
- La tâche horaire de GitHub (calendriers d'abonnement, notifications) ne passe en réalité que toutes les 6 heures environ, avec jusqu'à 10 heures d'écart (constaté du 17 au 26 décembre dans l'onglet Actions). GitHub ne garantit pas l'heure des tâches programmées.

**En attente d'une décision d'Ayoub**
- Neuf idées pour faciliter la confection du planning (30/11). Ne rien commencer sans son choix :
  1. socle commun (scanner, IRM 1, écho…) et part de chacun, spécialités servies d'abord ;
  2. équité calculée sur 12 mois ;
  3. minimum par mois pour garder une compétence, maximum du même poste par semaine ;
  4. « Mes postes » : chacun indique ce qu'il aime ou préfère éviter ;
  5. « Mes souhaits du mois », déposés avec les absences ;
  6. « Ma semaine type » dans la fiche médecin ;
  7. RCP prises en compte avant de générer le planning ;
  8. « Pourquoi ? » sur une case ou un poste fermé, effet d'une absence avant de l'accepter ;
  9. page « Comment est fait le planning » et « Signaler une erreur ».
- Pour la première, il doit aussi donner la liste des postes du socle commun.

**Derniers travaux** (le plus récent en premier ; le 19 et le 21/12, l'assistant n'était pas noté)
- 28/12, Codex : couleurs fixes des spécialités RCP, identiques dans Général et Mon planning, RCP personnelles mises en évidence.
- 27/12, Claude : audit — publication refusée si un autre administrateur a publié entre-temps, écritures d'un seul tenant, lectures réservées dans les règles, congés, RCP et astreintes aux cas limites, notifications reprises.
- 26/12, Codex : tableau Général à l’essai, matin vert menthe et après-midi bleu ciel avec liserés assortis.
- 26/12, Claude : création de ce fichier, pour se passer le relais entre Claude et Codex.
- 26/12, Claude : page Général, même taille et même épaisseur de texte partout, matin jaune et après-midi bleu ; barre d'état de l'iPhone de la couleur du bandeau (`139042d`).
- 26/12, Claude : page Général en un seul tableau, à trier par poste, médecin ou date (`5ff7999`, `5a72fef`).
- 22/12, Claude : import du planning fait à la main, choix des noms non reconnus à garder (`38348b3`) ; publication GitHub plus fiable (`321ab1b`) ; un test instable corrigé (`4de1d46`).
- 21/12 : interface Moderne V3, retour Classique conservé (`419c012`, `39f8523`).
- 19/12 : interface Premium réversible (`b313e35`, `5ffd9f4`) ; ouverture des PR 1 et 2.
