# OuiCare / Impulxe Care – Backend (API REST)

Backend de la plateforme de collecte caritative à paliers **OuiCare** (initiative Impulxe Care 2026).
Il expose une API REST documentée (OpenAPI / Swagger) consommée par le frontend.

*Chaque geste compte.*

---

## 1. Ce que fait le backend

| Domaine | Fonctions |
|---|---|
| Campagnes | Deux campagnes indépendantes (Sakassou, Touzoubo), objectif, compteur des **seuls dons validés**, paliers, journal des réalisations |
| Paliers | Déblocage automatique au seuil ; statuts *À débloquer → Débloqué → En cours de réalisation → Réalisé* (les deux derniers sont manuels) |
| Contributions | Particulier / Business / Association / Anonyme, don financier ou matériel, paiement en ligne via **SasPay**, dons physiques saisis par un admin puis vérifiés |
| Espace personnel | Connexion sans mot de passe par **code OTP** (e-mail ou téléphone), historique, cumul par campagne, attestation PDF |
| Reconnaissance | Carte de remerciement PDF (maquette « Don reçu »), attestation de reconnaissance PDF avec référence unique vérifiable, e-mail de remerciement |
| Administration | Rôles (super admin, finances, contenu, lecteur), vérification des paiements, dons physiques, réaffectation encadrée, contributeurs, dépenses, rapports, export CSV, journal de suivi |
| Divers | Nominations (« Nominer un proche »), contact, équipe, associations, frise « À propos », statistiques globales |

## 2. Stack

Python 3.11+ · Django 5.2 · Django REST Framework · SimpleJWT · drf-spectacular (Swagger) · PostgreSQL (SQLite par défaut en local) · ReportLab (PDF) · Docker (optionnel).
Aucun service payant n'est requis pour lancer et tester le projet.

## 3. Installation rapide

### Windows (PowerShell)
```powershell
cd backend
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # venv + dépendances + .env + migrations + données de test
powershell -File scripts\run.ps1                              # http://localhost:8000
```

### Linux / macOS / Git Bash
```bash
cd backend
bash scripts/setup.sh
bash scripts/run.sh
```

### Avec PostgreSQL (recommandé avant la production)
```bash
docker compose up -d db
# dans .env :
DATABASE_URL=postgres://impulxe:impulxe@localhost:5432/impulxe
python manage.py migrate && python manage.py seed
```
Tout en Docker : `docker compose --profile full up --build`.

### Liens utiles une fois lancé
- **Le site OuiCare (dossier `Frontend/`, servi par ce backend)** : http://localhost:8000/
- Swagger (tester l'API dans le navigateur) : http://localhost:8000/api/docs/
- ReDoc : http://localhost:8000/api/redoc/
- Schéma OpenAPI (à donner au développeur frontend) : http://localhost:8000/api/schema/
- Admin Django (secours) : http://localhost:8000/django-admin/

## 4. Comptes de test (créés par `python manage.py seed`)

| Rôle | Identifiant | Mot de passe | Droits |
|---|---|---|---|
| Super administrateur | admin@ouicare.test | `Admin@2026!` | Tout, y compris utilisateurs, journal, réaffectation |
| Administrateur finances | finance@ouicare.test | `Finance@2026!` | Contributions, dons physiques, dépenses, rapports, attestations |
| Administrateur contenu | contenu@ouicare.test | `Contenu@2026!` | Campagnes, paliers, journal des réalisations, contenu du site |
| Lecteur | lecteur@ouicare.test | `Lecteur@2026!` | Lecture seule (rapports, contributions) |
| Contributeur | aminata@example.com | — (code OTP) | Espace personnel |

Le contributeur de test a l'exemple du cahier des charges : 200 + 300 + 1 000 FCFA = **1 500 FCFA** sur Sakassou, plus 2 500 FCFA sur Touzoubo.
`python manage.py seed --reset` remet les données de démonstration à zéro.

> ⚠️ Les montants des objectifs et des paliers du seed sont des **exemples** (le cahier des charges indique qu'ils restent à définir). Ils se modifient via l'API admin.

## 5. Structure

```
backend/
├── config/            settings, urls (toutes les routes sont listées dans config/urls.py)
├── apps/
│   ├── accounts/      utilisateurs, rôles, OTP, JWT
│   ├── campaigns/     campagnes, paliers, journal des réalisations
│   ├── contributions/ contributions, dons physiques, réaffectations, nominations, espace perso
│   ├── payments/      interface fournisseur + SasPay + simulateur, webhooks
│   ├── certificates/  attestations et cartes de remerciement PDF
│   ├── notifications/ e-mail (WhatsApp/SMS prêts à brancher)
│   ├── reports/       dépenses, rapports, export CSV
│   ├── audit/         journal des opérations sensibles
│   └── core/          contenu du site, statistiques, seed
├── tests/             46 tests automatisés
├── scripts/           setup / run / test (.ps1 et .sh) + smoke_test.py
└── static/branding/   logo officiel OuiCare (non modifié)
```

## 6. Guide pour le développeur frontend

Le frontend actuel (`Frontend/`) est déjà branché sur cette API : voir `Frontend/README.md`.
Toutes les routes sont sous `/api/v1/`. Montants en **FCFA entiers**. Authentification : `Authorization: Bearer <access>`.
`GET /api/v1/site/` renvoie l'identité (couleurs, slogan, logo), les montants suggérés (500 / 1 000 / 2 500) et les listes de choix.

### Parcours de don
1. `GET /campaigns/` puis `GET /campaigns/{slug}/` (paliers, prochain palier, dernières actualités).
2. `POST /contributions/` avec `campaign` (slug), `donor_type`, `first_name`, `last_name`, `email`, `amount`, `public_name_consent`…
   Réponse : `reference`, `access_token` (**à conserver**, ex. sessionStorage) et `payment.checkout_url`.
3. Rediriger vers `payment.checkout_url` (page SasPay, ou page simulée en dev).
4. Après paiement, SasPay (ou le simulateur) renvoie vers `FRONTEND_URL/merci.html?reference=…&token=…` (`PAYMENT_RETURN_PATH`).
5. La page de retour appelle `GET /contributions/{reference}/status/?token=…` toutes les 3 s jusqu'à `confirmed` ou `failed`.
   `unlocked_milestones` liste les paliers débloqués par ce don → **déclencher l'animation**.
6. Carte : `GET /contributions/{reference}/card/?token=…&show_name=true|false` (PDF).
7. Échec : `POST /contributions/{reference}/pay/?token=…` relance un paiement.

Don matériel : `kind=material` + `material_description` (+ téléphone ou e-mail) ; pas de paiement, l'équipe valide à réception.

### Espace personnel
`POST /auth/otp/request/ {identifier}` → `POST /auth/otp/verify/ {identifier, code}` → jetons JWT.
Puis `GET /me/`, `/me/summary/`, `/me/contributions/`, `/me/certificate/pdf/`. Rafraîchir avec `POST /auth/token/refresh/`.
Les dons faits avant la connexion avec le même e-mail / téléphone sont rattachés automatiquement.

### Administration
`POST /auth/admin/login/ {email, password}` puis routes `/api/v1/admin/...` (voir Swagger, sections « Admin – … »).

## 7. Paiement SasPay

Le paiement passe par une **interface** (`apps/payments/providers/base.py`). Deux implémentations :
- `mock` (par défaut, développement uniquement, interdit si `DEBUG=False`) : page de paiement simulée pour tester sans compte.
- `saspay` : SasPay (https://docs.saspay.me) en mode **page de paiement hébergée** (`POST /checkout-sessions/`).

### Configuration
```
PAYMENT_PROVIDER=saspay
SASPAY_ENV=sandbox                 # puis live
SASPAY_SECRET_KEY=sk_test_...      # clé de portée PAYIN ou BOTH (tableau de bord SasPay)
SASPAY_WEBHOOK_SECRET=...          # signing_secret affiché UNE seule fois à la création du webhook
BACKEND_URL=https://api.votre-domaine.ci
FRONTEND_URL=https://votre-domaine.ci
```
Dans le tableau de bord SasPay, créer un webhook vers `{BACKEND_URL}/api/v1/payments/webhooks/saspay/`
avec les événements `transaction.success`, `transaction.failed`, `transaction.cancelled`.
Planifier `python manage.py sync_payments` toutes les 10 minutes (revérifie les paiements en attente, expire ceux de plus de 24 h).

### Sécurité des paiements
- Une contribution n'est **jamais** confirmée sur déclaration du client : le backend réinterroge SasPay (`GET /checkout-sessions/{id}/` puis `GET /payments/{id}/verify/`), y compris à la réception d'un webhook.
- Signature des webhooks vérifiée (HMAC-SHA256 sur `timestamp.corps`, tolérance 5 min, comparaison à temps constant), rejeux ignorés.
- Montant payé inférieur au montant attendu → pas de confirmation, anomalie enregistrée pour contrôle.
- Identifiant de transaction unique en base (pas de doublon).

### Hypothèses NON vérifiées (à confirmer avec un compte SasPay)
1. **Nom du prestataire** : la demande parle de « saaspay ». Le service trouvé est **SasPay** (saspay.me), qui couvre la Côte d'Ivoire en XOF. Si ce n'est pas le bon, seul `providers/saspay.py` est à remplacer.
2. Le champ `transaction` d'une session de paiement peut être un identifiant ou un objet : les deux sont gérés.
3. Le webhook ne documente pas `metadata` : la contribution est retrouvée par l'identifiant de transaction, puis par la référence `OC-…` placée dans la description, puis en revérifiant les paiements en attente récents.
4. Les réseaux disponibles en Côte d'Ivoire (Orange Money, MTN, Moov, Wave) et leurs codes exacts ne sont pas listés publiquement (`GET /networks/` avec un compte). Moov n'apparaît pas dans la documentation lue.
5. Les **frais** SasPay ne sont pas publiés. `SASPAY_FEE_CHARGE_MODE=ADD_ON` fait payer les frais au donateur, `DEDUCTED` les retire du don.
6. SasPay exige un e-mail client : si le donateur n'en donne pas, `SASPAY_FALLBACK_EMAIL` est utilisé.

En sandbox SasPay, le **dernier chiffre** du numéro de téléphone décide du résultat : 0 = succès, 1 = échec, 2 = solde insuffisant, 9 = reste en attente.

## 8. Notifications
- Adresse de l'équipe : `CONTACT_EMAIL=ouicare007@gmail.com`. Elle reçoit les messages du formulaire de contact et les propositions de dons matériels (réponse directe possible : l'e-mail du donateur est en « Répondre à »). Elle sert aussi d'expéditeur et d'e-mail de secours SasPay.
- E-mail : envoi par Gmail (`smtp.gmail.com`, compte `ouicare007@gmail.com`). Renseigner `EMAIL_HOST_PASSWORD` dans `.env` avec un **mot de passe d'application** Google (validation en 2 étapes requise, puis https://myaccount.google.com/apppasswords). Tant qu'il est vide, les e-mails s'affichent dans la console du serveur.
- WhatsApp et SMS : **désactivés** (aucun service payant ajouté sans votre validation). Les messages sont journalisés avec le statut « non envoyé ». Le point de branchement est `apps/notifications/services.py`.
- Conséquence : la connexion OTP **par téléphone** n'envoie pas encore de SMS (le code s'affiche dans la console en dev). La connexion par e-mail fonctionne.

## 9. Tests
```bash
python manage.py test           # 46 tests automatisés
python scripts/smoke_test.py    # vérifie un serveur lancé en 10 secondes
```
Les tests manuels détaillés sont dans **TESTS_MANUELS.md**.

## 10. Avant la mise en production
- `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY` longue et secrète, `DJANGO_ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`.
- PostgreSQL, HTTPS, sauvegardes quotidiennes de la base et du dossier `media/`.
- `PAYMENT_PROVIDER=saspay` en `live` après validation complète en sandbox.
- Changer **tous** les mots de passe des comptes de test (ou ne pas lancer `seed` en production).
- `python manage.py collectstatic`, serveur `gunicorn` (voir `Dockerfile`).
- Données personnelles : vérifier les obligations auprès de l'ARTCI (Côte d'Ivoire) avant ouverture.

## 11. Points encore à définir (cahier des charges §14)
Seuils exacts des paliers, objectifs, détails de la deuxième localité (Touzoubo d'après la maquette), prestataire SMS/WhatsApp, frais de paiement, texte et signataire officiel de l'attestation.
