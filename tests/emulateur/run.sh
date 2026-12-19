#!/usr/bin/env bash
set -euo pipefail
racine="$(cd "$(dirname "$0")/../.." && pwd)"
travail="$(mktemp -d)"
trap 'rm -rf "$travail"' EXIT
cd "$travail"
CODE_EQUIPE=EQUIPE-FICTIVE-123 ADMIN_UID=AdminFictif1234 node "$racine/outils/regles_firestore.js" > firestore.rules
cp "$racine/tests/emulateur/regles.cjs" .
printf '%s\n' '{"firestore":{"rules":"firestore.rules"},"emulators":{"firestore":{"host":"127.0.0.1","port":8080},"ui":{"enabled":false},"singleProjectMode":true}}' > firebase.json
npm init -y >/dev/null
npm install --no-audit --no-fund --save-exact firebase@10.14.1 @firebase/rules-unit-testing@3.0.4 firebase-tools@13.35.1
# Aucun jeton ni projet réel, uniquement le préfixe demo- avec hôte de bouclage.
unset GOOGLE_APPLICATION_CREDENTIALS FIREBASE_TOKEN FIREBASE_CLE GCLOUD_PROJECT GOOGLE_CLOUD_PROJECT
./node_modules/.bin/firebase emulators:exec --only firestore --project demo-planning-regles 'node regles.cjs'
