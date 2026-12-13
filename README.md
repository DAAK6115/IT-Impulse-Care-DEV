# OuiCare — plateforme de dons d'Impulxe Care

> *Chaque geste compte.*

**OuiCare** est la plateforme de collecte solidaire de l'association **Impulxe**, créée pour l'initiative **Impulxe Care 2026** en Côte d'Ivoire.
Chaque action (une « campagne ») a son propre objectif, ses **paliers** à débloquer, et un compteur public qui n'affiche **que les dons réellement confirmés**.

Campagnes actuelles :

| Campagne | Lieu | Rubrique |
|---|---|---|
| Noël des Démunis | Sakassou | Solidarité |
| Soutenir la réussite scolaire des élèves | Touzoubo | Éducation |

Contact de l'équipe : **ouicare007@gmail.com**

---

## Sommaire

1. [Ce que fait la plateforme](#1-ce-que-fait-la-plateforme)
2. [Architecture](#2-architecture)
3. [Contenu du dépôt](#3-contenu-du-dépôt)
4. [Démarrage rapide](#4-démarrage-rapide)
5. [Configuration (`.env`)](#5-configuration-env)
6. [Utiliser le site](#6-utiliser-le-site)
7. [Le parcours de don](#7-le-parcours-de-don)
8. [Administration](#8-administration)
9. [API](#9-api)
10. [E-mails](#10-e-mails)
11. [Paiement en ligne (SasPay)](#11-paiement-en-ligne-saspay)
12. [Tests](#12-tests)
13. [Mise en production](#13-mise-en-production)
14. [Dépannage](#14-dépannage)
15. [Reste à faire](#15-reste-à-faire)
16. [Crédits](#16-crédits)

---

## 1. Ce que fait la plateforme

### Pour les donateurs
- Choisir une initiative et donner **en ligne** (Mobile Money / carte via SasPay), à partir de 100 FCFA.
- Donner **en tant que** particulier, entreprise, association ou de façon anonyme.
- Proposer un **don matériel ou un service** (kits scolaires, transport, bénévolat…) : pas de paiement, l'équipe recontacte le donateur.
- Recevoir une **carte de remerciement** (image PNG, PDF officiel, envoi par e-mail) et la partager.
- Voir la **progression réelle** de la collecte et des paliers débloqués grâce à son don.
- Écrire à l'équipe via le **formulaire de contact**.

### Pour l'équipe Impulxe
- Gérer les campagnes, leurs paliers (*À débloquer → Débloqué → En cours de réalisation → Réalisé*) et le journal des réalisations.
- Suivre et vérifier les contributions, saisir les **dons remis en main propre** avec justificatif.
- Gérer les dépenses, produire des rapports et un export CSV.
- Délivrer des **attestations PDF** à référence vérifiable.
- Recevoir par e-mail les messages de contact et les propositions de dons matériels.
- Tracer les opérations sensibles dans un journal (qui a fait quoi, quand).

### Règles importantes
- Un don n'est compté **qu'une fois le paiement confirmé** par le prestataire. Le backend revérifie toujours auprès de SasPay et ne croit jamais le navigateur sur parole.
- Chaque campagne a sa **caisse séparée**. Changer un don de campagne est exceptionnel, réservé au super administrateur, et le donateur en est informé.
- Le nom d'un donateur n'est jamais publié sans son accord.

---

## 2. Architecture

```mermaid
flowchart LR
    V["Navigateur du donateur"] -->|"pages HTML/CSS/JS"| D
    V -->|"appels JSON /api/v1/"| D
    subgraph D["Backend Django (un seul serveur, port 8000)"]
        S["Site statique<br/>(dossier Frontend/)"]
        A["API REST<br/>(/api/v1/)"]
    end
    A --> B[("Base de données<br/>SQLite en local,<br/>PostgreSQL en production")]
    A <-->|"sessions de paiement,<br/>vérification, webhooks"| P["SasPay<br/>(ou simulateur en dev)"]
    A -->|"SMTP"| G["Gmail<br/>ouicare007@gmail.com"]
```

- **Frontend** : HTML, CSS et JavaScript sans framework ni étape de build (`Frontend/`). Fidèle à la maquette `OuiCare.pdf`.
- **Backend** : Python / Django 5.2 + Django REST Framework (`backend/`). Il expose l'API **et sert lui-même le site** : une seule adresse, pas de problème de CORS, et le retour après paiement fonctionne sans configuration.
- **Paiement** : SasPay en page de paiement hébergée ; un **simulateur** intégré permet de tout tester sans compte.
- **PDF** : cartes de remerciement et attestations générées par ReportLab.
- **Documentation de l'API** : Swagger / OpenAPI générés automatiquement.

---

## 3. Contenu du dépôt

```
IT-Impulse-Care-DEV/
├── README.md                ← ce fichier
├── OuiCare.pdf              maquette de référence (écrans du site)
├── Frontend/                le site public
│   ├── index.html           Accueil « Chaque geste compte. »
│   ├── contribuer.html      formulaire de don + progression de la collecte
│   ├── merci.html           confirmation, carte de remerciement, relance du paiement
│   ├── initiatives.html     campagnes (filtres par rubrique) et causes
│   ├── a-propos.html        histoire d'Impulxe (frise, photos)
│   ├── equipe.html          membres de l'équipe
│   ├── associations.html    associations partenaires
│   ├── contact.html         formulaire de contact
│   ├── assets/css/style.css couleurs, typographie, responsive
│   ├── assets/js/main.js    interactions + appels à l'API
│   ├── assets/img/          photos
│   └── README.md            détails du frontend
└── backend/                 l'API et le serveur
    ├── config/              réglages Django (settings.py) et routes (urls.py)
    ├── apps/
    │   ├── campaigns/       campagnes, paliers, journal des réalisations
    │   ├── contributions/   dons, dons physiques, réaffectations, nominations
    │   ├── payments/        SasPay, simulateur, webhooks
    │   ├── certificates/    cartes et attestations PDF
    │   ├── notifications/   e-mails (WhatsApp / SMS prêts à brancher)
    │   ├── accounts/        utilisateurs, rôles, connexion par code (OTP), jetons JWT
    │   ├── reports/         dépenses, rapports, export CSV
    │   ├── audit/           journal des opérations sensibles
    │   └── core/            contenu du site, statistiques, données de démo (seed)
    ├── tests/               tests automatisés
    ├── scripts/             installation, lancement, tests (.ps1 Windows / .sh Linux-macOS)
    ├── .env.example         modèle de configuration
    ├── TESTS_MANUELS.md     recette manuelle pas à pas
    ├── Dockerfile, docker-compose.yml
    └── README.md            documentation technique détaillée du backend
```

Non versionnés (voir `.gitignore`) : `backend/.env` (secrets), `backend/.venv/`, `backend/db.sqlite3`, `backend/media/`, et les dossiers de photos d'origine `Photos_ensemble/` et `Photos_Membres_mplx/`.

---

## 4. Démarrage rapide

### Prérequis
- **Python 3.11 ou plus récent** (testé avec 3.13) — https://www.python.org/downloads/ (cocher « Add Python to PATH » sous Windows)
- **Git**
- Optionnel : Docker (pour PostgreSQL)

Aucun compte payant n'est nécessaire pour lancer et tester le projet : le paiement est simulé et les e-mails s'affichent dans la console.

### Windows (PowerShell)
```powershell
git clone https://github.com/DAAK6115/IT-Impulse-Care-DEV.git
cd IT-Impulse-Care-DEV\backend

# Première fois : environnement Python, dépendances, .env, base de données, données de démonstration
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1

# À chaque fois : lancer le serveur
powershell -File scripts\run.ps1
```

### Linux / macOS / Git Bash
```bash
git clone https://github.com/DAAK6115/IT-Impulse-Care-DEV.git
cd IT-Impulse-Care-DEV/backend
bash scripts/setup.sh     # première fois
bash scripts/run.sh       # à chaque fois
```

### Ouvrir
| Quoi | Adresse |
|---|---|
| **Le site OuiCare** | http://localhost:8000/ |
| Documentation de l'API (Swagger, testable dans le navigateur) | http://localhost:8000/api/docs/ |
| Documentation de l'API (ReDoc) | http://localhost:8000/api/redoc/ |
| Administration Django (secours) | http://localhost:8000/django-admin/ |

> N'ouvrez pas les fichiers HTML en double-cliquant dessus (`file://`) : le navigateur bloque alors les appels à l'API. Passez toujours par http://localhost:8000/.

### Avec PostgreSQL (recommandé avant la production)
```bash
cd backend
docker compose up -d db
# dans backend/.env :
#   DATABASE_URL=postgres://impulxe:impulxe@localhost:5432/impulxe
python manage.py migrate
python manage.py seed
```
Tout en Docker (API + base) : `docker compose --profile full up --build`. Dans ce mode, l'image ne contient que le backend : le site doit être servi à part (voir [Mise en production](#13-mise-en-production)).

### Travailler sur le site avec un autre serveur
Le site peut aussi être ouvert avec l'extension **Live Server** de VS Code (port 5500), `npx serve` (port 3000) ou Vite (port 5173). Dans ce cas, il appelle automatiquement l'API sur `http://localhost:8000` : **le backend doit tourner en même temps**. Ces adresses sont déjà autorisées dans `CORS_ALLOWED_ORIGINS`.

---

## 5. Configuration (`.env`)

Le fichier `backend/.env` est créé à l'installation à partir de `backend/.env.example`. **Il contient des secrets : ne jamais le commiter ni l'envoyer par message.** Redémarrer le serveur après chaque modification.

| Variable | Rôle | Valeur en local |
|---|---|---|
| `DJANGO_SECRET_KEY` | Clé secrète de Django | à changer en production (longue et aléatoire) |
| `DJANGO_DEBUG` | Mode développement | `True` (mettre `False` en production) |
| `DJANGO_ALLOWED_HOSTS` | Noms de domaine acceptés | `localhost,127.0.0.1` |
| `BACKEND_URL` | Adresse publique du backend (webhooks, simulateur) | `http://localhost:8000` |
| `FRONTEND_URL` | Adresse publique du site (liens des e-mails, retour après paiement) | vide = même adresse que le backend |
| `SERVE_FRONTEND` | Le backend sert le dossier `Frontend/` | `True` |
| `PAYMENT_RETURN_PATH` | Page de retour après paiement | `merci.html` (défaut) |
| `CORS_ALLOWED_ORIGINS` | Sites autorisés à appeler l'API depuis une autre adresse | ports 8000, 5500, 3000, 5173 |
| `DATABASE_URL` | Base de données | vide = SQLite (`backend/db.sqlite3`) |
| `CONTACT_EMAIL` | Adresse de l'équipe (contact, dons matériels) | `ouicare007@gmail.com` |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | Serveur d'envoi | `smtp.gmail.com`, `587`, `True` |
| `EMAIL_HOST_USER` | Compte d'envoi | `ouicare007@gmail.com` |
| `EMAIL_HOST_PASSWORD` | Mot de passe d'application Google ([§ 10](#10-e-mails)) | vide = e-mails affichés dans la console |
| `DEFAULT_FROM_EMAIL` | Expéditeur | `OuiCare <ouicare007@gmail.com>` |
| `PAYMENT_PROVIDER` | `mock` (simulateur) ou `saspay` | `mock` |
| `SASPAY_ENV` | `sandbox` (test) ou `live` | `sandbox` |
| `SASPAY_SECRET_KEY` | Clé secrète SasPay | à fournir ([§ 11](#11-paiement-en-ligne-saspay)) |
| `SASPAY_WEBHOOK_SECRET` | Secret de signature des webhooks SasPay | à fournir |
| `SASPAY_FEE_CHARGE_MODE` | `ADD_ON` (frais payés par le donateur) ou `DEDUCTED` | vide |
| `SASPAY_FALLBACK_EMAIL` | E-mail transmis à SasPay si le donateur n'en donne pas | `ouicare007@gmail.com` |
| `OTP_TTL_MINUTES` | Durée de validité des codes de connexion | `10` |
| `OTP_DEBUG_ECHO` | En dev, renvoie le code OTP dans la réponse de l'API | `True` |
| `WHATSAPP_ENABLED` | Envoi WhatsApp (aucun fournisseur branché) | `False` |

---

## 6. Utiliser le site

| Page | Adresse | Données |
|---|---|---|
| Accueil | `/` | statique |
| Je contribue | `/contribuer.html` (ou `?campagne=<slug>` pour présélectionner) | campagnes ouvertes et compteurs réels |
| Merci | `/merci.html?reference=…&token=…` | statut réel du don |
| Nos initiatives | `/initiatives.html` | campagnes, progression, filtres par rubrique |
| À propos, L'équipe, Associations | `/a-propos.html`, `/equipe.html`, `/associations.html` | statique |
| Contact | `/contact.html` | envoi à l'équipe |

### Données de démonstration
`python manage.py seed` crée les deux campagnes avec leurs paliers, des dons d'exemple, des dépenses, des actualités et les comptes de test ([§ 8](#8-administration)).
`python manage.py seed --reset` efface les données métier et recrée la démonstration.

> Les objectifs (1 000 000 et 862 000 FCFA) et les seuils des paliers du seed sont des **exemples** : les montants définitifs restent à fixer, puis à saisir via l'administration.

---

## 7. Le parcours de don

```mermaid
sequenceDiagram
    actor D as Donateur
    participant S as Site (contribuer.html / merci.html)
    participant A as API OuiCare
    participant P as SasPay (ou simulateur)

    D->>S: Choisit l'initiative, le profil et le montant
    S->>A: POST /contributions/
    A-->>S: référence, jeton d'accès, lien de paiement
    S->>P: Redirection vers la page de paiement
    D->>P: Paie (Mobile Money ou carte)
    P-->>A: Webhook signé (transaction.success)
    A->>P: Revérifie le paiement
    P->>S: Retour sur merci.html?reference=…&token=…
    loop toutes les 3 secondes tant que le paiement est en attente
        S->>A: GET /contributions/{référence}/status/
    end
    A-->>S: confirmed + paliers débloqués
    S-->>D: Carte de remerciement (PNG, PDF), partage
    A-->>D: E-mail de remerciement avec la carte PDF
```

Points à connaître :
- **Référence** du don : format `OC-2026-XXXXXXXX`. Le **jeton d'accès** (`token`) donne seul accès au statut et à la carte du don ; il est gardé dans l'onglet du navigateur (`sessionStorage`).
- **Statuts** d'un don : `pending` (en attente) → `confirmed` (confirmé) ou `failed` (échoué) ; `cancelled` si l'équipe l'annule.
- **Échec** : la page Merci propose « Réessayer le paiement », sans ressaisir le formulaire.
- **Don matériel** : aucun paiement. Le donateur doit laisser un e-mail ou un téléphone, l'équipe reçoit une alerte sur ouicare007@gmail.com, puis confirme le don dans l'administration à la réception. L'attestation PDF n'est disponible qu'après cette confirmation.
- **Simulateur (développement)** : la page de paiement simulée propose « Simuler un paiement réussi » ou « Simuler un échec », puis renvoie sur la page Merci comme le ferait SasPay. Il est automatiquement désactivé si `DJANGO_DEBUG=False`.

---

## 8. Administration

Il n'y a pas encore d'interface d'administration dédiée dans le site. L'équipe travaille via :
- **Swagger** (http://localhost:8000/api/docs/) : se connecter avec `POST /auth/admin/login/`, copier le jeton `access`, cliquer sur **Authorize** (en haut) et coller le jeton seul, sans « Bearer ». Toutes les routes « Admin – … » sont alors utilisables.
- **L'administration Django** (http://localhost:8000/django-admin/), en secours, avec les mêmes identifiants.

### Rôles
| Rôle | Droits |
|---|---|
| Super administrateur | tout, y compris les utilisateurs, le journal d'audit et la réaffectation d'un don |
| Administrateur finances | contributions, dons physiques, vérifications, dépenses, rapports, attestations |
| Administrateur contenu | campagnes, paliers, journal des réalisations, équipe, partenaires, frise |
| Lecteur | lecture seule (rapports, contributions) |

### Comptes de test (créés par `seed`)
| Rôle | Identifiant | Mot de passe |
|---|---|---|
| Super administrateur | admin@ouicare.test | `Admin@2026!` |
| Administrateur finances | finance@ouicare.test | `Finance@2026!` |
| Administrateur contenu | contenu@ouicare.test | `Contenu@2026!` |
| Lecteur | lecteur@ouicare.test | `Lecteur@2026!` |
| Contributeur | aminata@example.com | connexion par code (OTP) |

> ⚠️ Ces comptes sont publics (ils figurent dans ce dépôt). **Ne jamais lancer `seed` en production**, ou changer immédiatement tous ces mots de passe.

### Tâches courantes
| Besoin | Route (préfixe `/api/v1/admin/`) |
|---|---|
| Enregistrer un don remis en main propre | `POST contributions/` (avec justificatif) |
| Valider / rejeter un don | `POST contributions/{id}/verify/`, `POST contributions/{id}/reject/` |
| Revérifier un paiement auprès de SasPay | `POST contributions/{id}/sync/` |
| Renvoyer l'e-mail de remerciement | `POST contributions/{id}/resend-thanks/` |
| Changer un don de campagne (super admin) | `POST contributions/{id}/reallocate/` |
| Faire avancer un palier | `POST milestones/{id}/set-status/` |
| Lire les messages de contact | `GET contact-messages/` |
| Rapport financier / export | `GET reports/summary/`, `GET reports/contributions.csv` |
| Voir les e-mails envoyés (et les échecs) | `GET notifications/` |

---

## 9. API

Toutes les routes sont sous **`/api/v1/`**. Montants en **FCFA entiers** (XOF). Authentification par jeton : en-tête `Authorization: Bearer <access>`.
La liste complète, avec les champs et des exemples, est dans Swagger ; le schéma OpenAPI est sur `/api/schema/`.

| Domaine | Routes principales |
|---|---|
| Site | `GET health/`, `GET site/`, `GET stats/`, `GET team/`, `GET partners/`, `GET timeline/`, `POST contact/` |
| Campagnes | `GET campaigns/`, `GET campaigns/{slug}/`, `GET campaigns/{slug}/milestones/`, `GET posts/` |
| Dons | `POST contributions/`, `GET contributions/{ref}/status/?token=`, `POST contributions/{ref}/pay/?token=`, `GET contributions/{ref}/card/?token=&show_name=` |
| Divers | `POST nominations/`, `GET certificates/verify/{ref}/` |
| Espace personnel | `POST auth/otp/request/`, `POST auth/otp/verify/`, `GET me/`, `GET me/summary/`, `GET me/contributions/`, `GET me/certificate/pdf/` |
| Paiement | `POST payments/webhooks/saspay/` (appelé par SasPay) |
| Administration | `POST auth/admin/login/`, `POST auth/token/refresh/`, puis `admin/…` ([§ 8](#8-administration)) |

Côté site, tous les appels passent par la fonction `api()` de `Frontend/assets/js/main.js`.
Par défaut le site appelle l'API **à sa propre adresse** (`/api/v1`). Pour viser un autre backend, ajouter avant `main.js` :
```html
<script>window.OUICARE_API_BASE = "https://api.exemple.ci/api/v1";</script>
```

---

## 10. E-mails

### Ce qui est envoyé
| E-mail | Destinataire | Quand |
|---|---|---|
| Remerciement + carte PDF | donateur (s'il a donné un e-mail) | don confirmé |
| Nouveau message de contact | **ouicare007@gmail.com** (« Répondre » écrit à l'expéditeur) | formulaire de contact |
| Proposition de don matériel | **ouicare007@gmail.com** (« Répondre » écrit au donateur) | don matériel enregistré |
| Code de connexion | donateur | connexion à l'espace personnel |
| Invitation « Nominer un proche » | personne invitée | nomination via l'API |
| Changement de campagne | donateur | réaffectation par un super admin |

Chaque envoi est enregistré (statut envoyé / échec, avec l'erreur) et consultable dans l'administration.

### Activer l'envoi réel par Gmail
Tant que `EMAIL_HOST_PASSWORD` est vide, les e-mails ne partent pas : ils s'affichent dans la fenêtre du serveur. Pour les envoyer :
1. Se connecter au compte Google **ouicare007@gmail.com**.
2. Activer la **validation en deux étapes** (Compte Google → Sécurité).
3. Créer un **mot de passe d'application** : https://myaccount.google.com/apppasswords (nom : « OuiCare »). Google affiche 16 caractères.
4. Le coller dans `backend/.env` : `EMAIL_HOST_PASSWORD=xxxxxxxxxxxxxxxx` (sans espaces), puis redémarrer le serveur.

Ne pas utiliser le mot de passe habituel du compte : Gmail le refuse pour l'envoi depuis une application.
Gmail limite l'envoi à environ 500 e-mails par jour ; au-delà, prévoir un service d'envoi dédié (il suffit de changer les variables `EMAIL_*`).

---

## 11. Paiement en ligne (SasPay)

Par défaut, `PAYMENT_PROVIDER=mock` : paiement **simulé**, aucun argent ne circule. Pour encaisser de vrais dons :

1. Ouvrir un compte sur SasPay (https://docs.saspay.me), d'abord en **sandbox**.
2. Dans `backend/.env` :
   ```
   PAYMENT_PROVIDER=saspay
   SASPAY_ENV=sandbox
   SASPAY_SECRET_KEY=sk_test_...        # clé de portée PAYIN ou BOTH
   SASPAY_WEBHOOK_SECRET=...            # affiché une seule fois à la création du webhook
   BACKEND_URL=https://<adresse publique du backend>
   ```
3. Dans le tableau de bord SasPay, créer un webhook vers `{BACKEND_URL}/api/v1/payments/webhooks/saspay/` avec les événements `transaction.success`, `transaction.failed`, `transaction.cancelled`.
   Le backend doit être joignable depuis Internet (en local, utiliser un tunnel de type ngrok ou cloudflared).
4. Planifier `python manage.py sync_payments` **toutes les 10 minutes** (revérifie les paiements en attente, expire ceux de plus de 24 h).
5. En sandbox, le **dernier chiffre du numéro de téléphone** décide du résultat : 0 = succès, 1 = échec, 2 = solde insuffisant, 9 = reste en attente.
6. Une fois tout validé : `SASPAY_ENV=live` et la clé `sk_live_…`.

Sécurité : webhooks signés (HMAC-SHA256, tolérance 5 min, rejeux ignorés), montant payé contrôlé, transaction unique en base, et aucun don confirmé sans revérification auprès de SasPay.

Certaines hypothèses sur l'API SasPay restent à confirmer avec un vrai compte (réseaux disponibles en Côte d'Ivoire, frais, format exact des webhooks) : voir la section 7 de [backend/README.md](backend/README.md).
Changer de prestataire (CinetPay, PayDunya…) ne touche que le paiement : un nouveau fichier dans `backend/apps/payments/providers/` et une ligne dans `providers/__init__.py`, sans modifier le reste du code.

---

## 12. Tests

| Test | Commande (depuis `backend/`) | Ce qu'il vérifie |
|---|---|---|
| Tests automatisés (54) | `powershell -File scripts\test.ps1` ou `bash scripts/test.sh` | règles métier, paiements, SasPay, rôles, e-mails, service du site |
| Vérification express (17 points) | `.\.venv\Scripts\python.exe scripts\smoke_test.py` (serveur lancé) | un serveur en marche : don, paiement simulé, carte, OTP, admin |
| Recette manuelle (~30 min) | suivre [backend/TESTS_MANUELS.md](backend/TESTS_MANUELS.md) | tout le fonctionnement, pas à pas, via Swagger |

Test du site à la main : lancer le serveur, ouvrir http://localhost:8000/contribuer.html, faire un don, cliquer sur « Simuler un paiement réussi » et vérifier la page Merci et le compteur. Recommencer avec « Simuler un échec » pour voir « Réessayer le paiement ».

---

## 13. Mise en production

### Liste de contrôle
- [ ] `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY` longue et secrète, `DJANGO_ALLOWED_HOSTS=ouicare.ci,…`
- [ ] HTTPS obligatoire, `BACKEND_URL` et `FRONTEND_URL` en `https://`
- [ ] PostgreSQL (`DATABASE_URL`) et **sauvegardes quotidiennes** de la base et du dossier `backend/media/`
- [ ] `PAYMENT_PROVIDER=saspay`, `SASPAY_ENV=live` après validation complète en sandbox, webhook déclaré
- [ ] `sync_payments` planifié toutes les 10 minutes (cron ou tâche planifiée)
- [ ] Envoi des e-mails configuré et testé ([§ 10](#10-e-mails))
- [ ] Pas de `seed` (ou mots de passe des comptes de test changés), vrais administrateurs créés
- [ ] `python manage.py collectstatic`, serveur `gunicorn` (voir `backend/Dockerfile`)
- [ ] Montants des objectifs et des paliers définitifs saisis
- [ ] Obligations sur les données personnelles vérifiées auprès de l'**ARTCI** (Côte d'Ivoire)

### Servir le site en production
En production, le site (fichiers statiques) est servi par un serveur web comme **nginx**, qui transmet `/api/` au backend. Mettre `SERVE_FRONTEND=False` et `FRONTEND_URL` = adresse du site. Exemple de configuration nginx (à adapter) :
```nginx
server {
    server_name ouicare.ci;
    root /srv/ouicare/Frontend;
    index index.html;

    location /api/          { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host; proxy_set_header X-Forwarded-Proto $scheme; }
    location /django-admin/ { proxy_pass http://127.0.0.1:8000; proxy_set_header Host $host; proxy_set_header X-Forwarded-Proto $scheme; }
    location /static/       { alias /srv/ouicare/backend/staticfiles/; }
    location /media/        { alias /srv/ouicare/backend/media/; }
}
```
Le site et l'API étant sur la même adresse, aucun réglage CORS n'est nécessaire.

---

## 14. Dépannage

| Problème | Cause probable / solution |
|---|---|
| Le site affiche « Le serveur OuiCare est injoignable » | Le backend n'est pas lancé : `powershell -File scripts\run.ps1` dans `backend/`. |
| Les compteurs restent à « … » ou « – » | Page ouverte en `file://` ou backend arrêté. Ouvrir http://localhost:8000/. |
| `scripts\setup.ps1` refuse de s'exécuter | Lancer avec `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1`. |
| `python` introuvable | Installer Python 3.11+ en cochant « Add Python to PATH », puis rouvrir le terminal. |
| Port 8000 déjà utilisé | `.\.venv\Scripts\python.exe manage.py runserver 8001`, mettre `BACKEND_URL=http://localhost:8001` dans `.env` et ouvrir http://localhost:8001/. |
| Site ouvert avec un autre serveur (autre port) : erreurs CORS | Ajouter l'adresse du site à `CORS_ALLOWED_ORIGINS` dans `.env` et redémarrer. |
| Les e-mails n'arrivent pas | Sans `EMAIL_HOST_PASSWORD`, ils s'affichent dans la console : c'est normal. Avec Gmail : vérifier le mot de passe d'application et consulter les envois en échec dans l'administration (Notifications). |
| « Le service de paiement est indisponible » | En production avec `mock` (interdit hors DEBUG), ou clé SasPay absente / invalide. |
| Le don reste « Paiement en attente » | Le webhook SasPay n'atteint pas le backend (adresse non publique) : vérifier `BACKEND_URL` et le webhook, ou utiliser « Actualiser ». `sync_payments` rattrape les oublis. |
| Repartir de données propres | `.\.venv\Scripts\python.exe manage.py seed --reset` |

---

## 15. Reste à faire

- **Envoi réel des e-mails** : créer le mot de passe d'application Gmail ([§ 10](#10-e-mails)).
- **Compte SasPay** : clés sandbox puis live, webhook, validation des hypothèses non vérifiées ([§ 11](#11-paiement-en-ligne-saspay)).
- **Espace personnel** dans le site (connexion par code, historique, attestation) : l'API existe, la page reste à créer ; le bouton « Mon compte » affiche « bientôt disponible ».
- **« Nominer un proche »** : le site partage un lien ; l'envoi d'invitations par l'API (`POST /nominations/`) n'est pas encore branché, et le compteur « nominations » ne compte que les invitations faites via l'API.
- **Interface d'administration** dédiée (aujourd'hui : Swagger et l'administration Django).
- **SMS / WhatsApp** : aucun fournisseur choisi (la connexion par téléphone n'envoie pas encore de SMS).
- **Contenu** : montants définitifs des objectifs et paliers, texte et signataire officiel de l'attestation, détails de la campagne de Touzoubo.
- **Hébergement** : nom de domaine, serveur, HTTPS, sauvegardes.
- **Licence** du code à définir.

---

## 16. Crédits

- Projet porté par l'association **Impulxe** — initiative Impulxe Care 2026.
- Maquette : `OuiCare.pdf`. Logo officiel OuiCare : `backend/static/branding/logo-ouicare.png` (ne pas modifier).
- Photos de `Frontend/assets/img/causes/` : Wikimedia Commons, licences libres (CC BY, CC BY-SA, CC0). **Les crédits affichés sous chaque photo sont obligatoires** pour les licences CC BY / CC BY-SA : ne pas les retirer.
- Polices : Plus Jakarta Sans et Caveat.

Contact : **ouicare007@gmail.com**
