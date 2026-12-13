# OuiCare — Frontend

Maquette HTML/CSS/JS fidèle au document `OuiCare.pdf` (aucune installation, aucun build).

## Lancer
Ouvrir `index.html` dans le navigateur (ou `npx serve .` / l'extension Live Server de VS Code).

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

## Notes
- Données fictives : montant collecté (`data-raised` / `data-goal` dans `contribuer.html`) et liste
  `INITIATIVES` dans `main.js`. À remplacer par les appels API du backend.
- Le formulaire redirige vers `merci.html?type=financier&montant=2500&nom=Aminata%20K.`.
- Photos de `assets/img/causes/` : Wikimedia Commons, licences libres (CC BY, CC BY-SA, CC0).
  Les crédits affichés sous chaque photo sont obligatoires pour les licences CC BY / CC BY-SA : ne pas les retirer.
