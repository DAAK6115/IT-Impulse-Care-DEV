# OuiCare — Frontend

Maquette HTML/CSS/JS fidèle au document `OuiCare.pdf` (aucune installation, aucun build).

## Lancer
Le site est branché sur le backend Django (`../backend`), qui le sert lui-même :
```powershell
cd backend
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1   # la première fois seulement
powershell -File scripts\run.ps1
```
Puis ouvrir **http://localhost:8000/**. Les dons, compteurs, initiatives et le formulaire de contact passent par l'API `/api/v1/`.

Avec Live Server (port 5500) ou `npx serve`, le site appelle automatiquement l'API sur `http://localhost:8000` :
le backend doit tourner à côté. Pour un autre backend, définir avant `main.js` :
`<script>window.OUICARE_API_BASE = "https://api.exemple.ci/api/v1"</script>`.
Ouvrir les fichiers directement (`file://`) ne fonctionne pas : le navigateur bloque les appels à l'API.

## Pages
| Fichier | Écran du PDF |
|---|---|
| `index.html` | 1 — Accueil « Chaque geste compte. » |
| `contribuer.html` | 2 — Formulaire de contribution + progression de la collecte |
| `merci.html` | 3 — Confirmation et carte de remerciement |
| `initiatives.html` | 4 — Nos initiatives (filtres par catégorie) |
| `a-propos.html` | 5 — À propos / Impulxe (frise et polaroïds) |
| `equipe.html` | L'équipe — membres d'Impulxe (photos dans `assets/img/membres/`) |
| `associations.html`, `contact.html` | Pages simples (absentes du PDF) |

## Structure
- `assets/css/style.css` — couleurs, typographie (Plus Jakarta Sans, Caveat) et responsive
- `assets/js/main.js` — en-tête commun, sélections du formulaire, carte PNG/PDF, partage, filtres
- `assets/img/` — photos extraites du PDF

## Parcours de don (branché sur l'API)
1. `contribuer.html` charge les campagnes ouvertes (`GET /campaigns/`, présélection avec `?campagne=<slug>`)
   et les compteurs réels (`GET /stats/`, dons confirmés uniquement).
2. « Contribuer » envoie `POST /contributions/`, puis redirige vers la page de paiement (SasPay, ou simulateur en dev).
   Un don matériel n'a pas de paiement : l'équipe est prévenue par e-mail et le donateur arrive sur `merci.html`.
3. Après paiement, retour sur `merci.html?reference=…&token=…` : la page interroge
   `GET /contributions/{ref}/status/` toutes les 3 s jusqu'à confirmation, affiche les paliers débloqués,
   propose « Réessayer le paiement » en cas d'échec et la carte PDF officielle (`/card/`).
4. `contact.html` envoie `POST /contact/` ; le message est transmis à ouicare007@gmail.com.

## Notes
- `INITIATIVES` dans `main.js` complète les campagnes de l'API (photos, rubriques secondaires) et sert de
  secours si le serveur est injoignable.
- Photos de `assets/img/causes/` : Wikimedia Commons, licences libres (CC BY, CC BY-SA, CC0).
  Les crédits affichés sous chaque photo sont obligatoires pour les licences CC BY / CC BY-SA : ne pas les retirer.
