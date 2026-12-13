# Tests manuels du backend OuiCare

Objectif : vérifier, sans écrire de code, que l'API répond correctement.
Durée : environ 30 minutes. Cochez chaque case au fur et à mesure.

## 0. Préparation

1. Installer et lancer (voir README) :
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
   powershell -File scripts\run.ps1
   ```
2. Repartir de données propres avant la série de tests : `.\.venv\Scripts\python.exe manage.py seed --reset`
3. Ouvrir **Swagger** : http://localhost:8000/api/docs/
   Pour chaque appel : cliquer sur la route → **Try it out** → remplir → **Execute**. Le code HTTP et la réponse s'affichent en dessous.
4. Garder la fenêtre du serveur visible : les e-mails (codes OTP, remerciements) s'y affichent.

**Test express (facultatif)** : dans un second terminal, `.\.venv\Scripts\python.exe scripts\smoke_test.py` doit afficher `17/17 vérifications réussies`.

> Astuce : les valeurs ci-dessous supposent un `seed --reset` juste avant. Si vous avez déjà fait des dons de test, les montants seront plus élevés : vérifiez alors l'**écart** plutôt que la valeur exacte.

---

## A. Pages publiques

- [ ] **A1. Santé** — `GET /api/v1/health/` → `200` et `{"status": "ok"}`.
- [ ] **A2. Infos du site** — `GET /api/v1/site/` → slogan « Chaque geste compte. », couleurs `#176B50` / `#7561A8`, `logo_url`. Ouvrir `logo_url` dans le navigateur : le logo OuiCare s'affiche.
- [ ] **A3. Liste des campagnes** — `GET /api/v1/campaigns/` → 2 campagnes (**notez leur `id`**, utilisé dans la partie E) :
  - Noël des Démunis (Sakassou) : `collected_amount` = **276 500**, `progress_percent` = 27,6
  - Touzoubo : `collected_amount` = **212 500**
- [ ] **A4. Détail d'une campagne** — `GET /api/v1/campaigns/noel-des-demunis-sakassou/` →
  - `milestones` : Toboggan = `unlocked`, les autres = `locked`
  - `next_milestone` : Trampoline, `remaining_amount` = 223 500
  - aucune adresse e-mail ni nom de famille de donateur dans la réponse (confidentialité).
- [ ] **A5. Statistiques globales** — `GET /api/v1/stats/` → `total_collected` = 489 000, `nominations_count` = 1.
- [ ] **A6. Journal des réalisations** — `GET /api/v1/posts/` → 2 publications, chacune avec `campaign_title`.
- [ ] **A7. Pages À propos** — `GET /api/v1/timeline/` → 3 dates (22/12/2025, 16/05/2026, 08/08/2026).

## B. Faire un don en ligne (paiement simulé)

- [ ] **B1. Créer la contribution** — `POST /api/v1/contributions/` avec :
  ```json
  {"campaign": "noel-des-demunis-sakassou", "donor_type": "individual",
   "first_name": "Jean", "last_name": "Konan", "email": "jean@example.com",
   "amount": 230000, "public_name_consent": true}
  ```
  → `201`, `status` = `pending`, présence de `reference`, `access_token` et `payment.checkout_url`.
  **Notez `reference` et `access_token`.**
- [ ] **B2. Le compteur ne bouge pas avant paiement** — `GET /api/v1/campaigns/noel-des-demunis-sakassou/` → toujours 276 500.
- [ ] **B3. Payer** — ouvrir `payment.checkout_url` dans le navigateur → page « Paiement simulé » avec le bon montant → choisir « Wave » → **Simuler un paiement réussi**.
- [ ] **B4. Statut** — `GET /api/v1/contributions/{reference}/status/` avec `token` = votre `access_token` →
  `status` = `confirmed`, `display_name` = « Jean K. », `campaign_collected_amount` = **506 500**,
  `unlocked_milestones` contient **Trampoline** (palier de 500 000 franchi).
- [ ] **B5. E-mail de remerciement** — dans la console du serveur : un e-mail « Merci pour votre geste – OuiCare » adressé à jean@example.com avec une pièce jointe PDF.
- [ ] **B6. Carte de remerciement** — ouvrir dans le navigateur :
  `http://localhost:8000/api/v1/contributions/{reference}/card/?token={access_token}` → PDF avec logo, « Merci », « Jean K. », 230 000 FCFA.
  Ajouter `&show_name=false` → la carte affiche « Un donateur anonyme ».
- [ ] **B7. Palier débloqué côté public** — `GET /api/v1/campaigns/noel-des-demunis-sakassou/` → Trampoline = `unlocked`, avec `unlocked_at` renseigné.

## C. Cas d'erreur des dons

- [ ] **C1. Montant trop faible** — `POST /contributions/` avec `"amount": 50` → `400`, message sur `amount`.
- [ ] **C2. Prénom manquant** — même chose avec `"first_name": ""` → `400`.
- [ ] **C3. Don anonyme** — `"donor_type": "anonymous"`, sans prénom ni e-mail → `201`.
- [ ] **C4. Business sans nom d'entreprise** — `"donor_type": "business"` sans `organization_name` → `400`.
- [ ] **C5. Paiement échoué** — créer une contribution, ouvrir son `checkout_url`, cliquer **Simuler un échec** → statut `failed`, compteur inchangé.
- [ ] **C6. Relancer le paiement** — `POST /api/v1/contributions/{reference}/pay/` avec le `token` → `201`, nouveau `checkout_url`, statut repassé à `pending`.
- [ ] **C7. Jeton invalide** — `GET /contributions/{reference}/status/` avec `token=faux` → `404`.
- [ ] **C8. Don matériel** — `POST /contributions/` avec `"kind": "material", "amount": 0, "material_description": "10 ballons", "phone": "0700000099"` → `201`, `payment` = `null`.

## D. Espace personnel (connexion par code)

- [ ] **D1. Demander un code** — `POST /api/v1/auth/otp/request/` `{"identifier": "aminata@example.com"}` → `200` ; le code est dans `debug_code` (mode dev) et dans l'e-mail affiché par la console.
- [ ] **D2. Mauvais code** — `POST /api/v1/auth/otp/verify/` avec `"code": "000000"` → `400`.
- [ ] **D3. Bon code** — `POST /api/v1/auth/otp/verify/` `{"identifier": "aminata@example.com", "code": "<code>"}` → `200`, `access` et `refresh`.
- [ ] **D4. S'authentifier dans Swagger** — bouton **Authorize** (en haut) → coller le jeton `access` (sans « Bearer ») → Authorize.
- [ ] **D5. Récapitulatif** — `GET /api/v1/me/summary/` → `total_amount` = **4 000** ; `by_campaign` : Sakassou **1 500** (200 + 300 + 1 000), Touzoubo **2 500**.
- [ ] **D6. Historique** — `GET /api/v1/me/contributions/` → 4 lignes avec date, montant, campagne, statut.
- [ ] **D7. Attestation** — `GET /api/v1/me/certificate/` → `reference` `ATT-2026-…` ; puis `GET /api/v1/me/certificate/pdf/` → bouton « Download file » → PDF « Attestation de reconnaissance pour contribution solidaire » au nom d'Aminata Kouamé.
- [ ] **D8. Vérification publique** — se déconnecter (**Authorize → Logout**), `GET /api/v1/certificates/verify/{reference ATT}/` → `valid: true`, aucun montant affiché.
- [ ] **D9. Accès refusé sans connexion** — `GET /api/v1/me/summary/` sans jeton → `401`.
- [ ] **D10. Rattachement automatique** — se connecter par OTP avec `jean@example.com` (test B) → `GET /me/contributions/` montre le don de 230 000 FCFA fait avant d'avoir un compte.

## E. Administration

Se connecter : `POST /api/v1/auth/admin/login/` puis **Authorize** avec le jeton `access`.

### Finances (finance@ouicare.test / `Finance@2026!`)
- [ ] **E1. Contributions en attente** — `GET /api/v1/admin/contributions/?status=pending` → contient le don physique d'Ibrahim Diallo (5 000, `channel` = `physical`) et le don matériel de Fatou Bamba.
- [ ] **E2. Enregistrer un don physique** — `POST /api/v1/admin/contributions/` :
  ```json
  {"campaign": <id Touzoubo>, "amount": 10000, "payment_method": "cash", "received_at": "2026-12-10",
   "proof_reference": "RECU-0100", "first_name": "Moussa"}
  ```
  → `201`, `status` = `pending`. Le compteur public de Touzoubo **ne change pas**.
- [ ] **E3. Doublon** — renvoyer exactement la même requête → `400` « Ce justificatif est déjà enregistré ».
- [ ] **E4. Valider** — `POST /api/v1/admin/contributions/{id}/verify/` `{"note": "Reçu contrôlé"}` → `confirmed` ; le compteur public de Touzoubo augmente de 10 000.
- [ ] **E5. Interdiction de forcer un paiement en ligne** — prendre une contribution `online` en attente (test C6) → `/verify/` → `403`.
- [ ] **E6. Rejeter** — sur une autre contribution en attente, `POST /reject/` `{"note": "Faux reçu"}` → `cancelled`.
- [ ] **E7. Rapport** — `GET /api/v1/admin/reports/summary/` → par campagne : montant collecté, nombre de contributeurs, transactions, répartition par moyen, dépenses (80 000 sur Sakassou), **solde** = collecté − dépenses.
- [ ] **E8. Export** — ouvrir `GET /api/v1/admin/reports/contributions.csv` → fichier CSV lisible dans Excel.
- [ ] **E9. Contributeurs** — `GET /api/v1/admin/contributors/` → noms, coordonnées, cumul, campagnes soutenues, attestations, messages envoyés.
- [ ] **E10. Dépense** — `POST /api/v1/admin/expenses/` `{"campaign": <id Sakassou>, "label": "Trampoline", "amount": 50000, "spent_on": "2026-12-11"}` → `201` ; le solde du rapport baisse de 50 000.

### Contenu (contenu@ouicare.test / `Contenu@2026!`)
- [ ] **E11. Créer un palier** — `POST /api/v1/admin/milestones/` `{"campaign": <id Touzoubo>, "title": "Ordinateur", "threshold_amount": 900000}` → `201`.
- [ ] **E12. Changer un statut** — `POST /api/v1/admin/milestones/{id Toboggan}/set-status/` `{"status": "in_progress"}` puis `{"status": "done"}` → `started_at` puis `completed_at` remplis.
- [ ] **E13. Photos d'enfants** — `POST /api/v1/admin/posts/` `{"campaign": <id Sakassou>, "title": "Distribution", "shows_minors": true, "is_published": true}` → `400`. Ajouter `"minors_consent_confirmed": true` → `201`.
- [ ] **E14. Pas d'accès à l'argent** — `POST /api/v1/admin/expenses/` → `403`.

### Lecteur (lecteur@ouicare.test / `Lecteur@2026!`)
- [ ] **E15.** `GET /api/v1/admin/reports/summary/` → `200` ; `POST /api/v1/admin/campaigns/` → `403`.

### Super administrateur (admin@ouicare.test / `Admin@2026!`)
- [ ] **E16. Réaffectation** — `POST /api/v1/admin/contributions/{id}/reallocate/` `{"to_campaign": <id Touzoubo>, "reason": "Décision du comité du 10/12"}` → `200`, `contributor_notified: true` si le donateur a un e-mail (e-mail visible dans la console). Avec le compte finances → `403`.
- [ ] **E17. Journal de suivi** — `GET /api/v1/admin/audit-logs/` → les actions précédentes (connexions, validations, réaffectation, export) avec auteur et date. Avec le compte finances → `403`.
- [ ] **E18. Comptes administrateurs** — `POST /api/v1/admin/users/` `{"email": "nouveau@ouicare.test", "password": "MotDePasse2026!", "role": "content"}` → `201` ; ce compte peut se connecter via `/auth/admin/login/`.

## F. Sécurité de base

- [ ] **F1.** `GET /api/v1/admin/contributions/` sans jeton → `401`.
- [ ] **F2.** Avec le jeton d'Aminata (contributrice) → `403`.
- [ ] **F3.** `POST /api/v1/auth/admin/login/` avec aminata@example.com → `400` (un contributeur n'accède pas à l'admin).
- [ ] **F4.** Faire 6 demandes de code OTP en moins d'une minute → la 6ᵉ répond `429` (limitation anti-abus).
- [ ] **F5. Webhook falsifié** — `POST /api/v1/payments/webhooks/saspay/` avec un corps quelconque et sans signature → `400` (visible dans `GET /api/v1/admin/webhook-events/` avec `signature_valid: false`).

## G. SasPay sandbox (quand vous aurez un compte)

1. Créer un compte **sandbox** sur https://app.saspay.me, générer une clé `sk_test_…` (portée PAYIN).
2. Exposer le backend (ex. `ngrok http 8000`), mettre l'URL publique dans `BACKEND_URL`.
3. Créer le webhook vers `{BACKEND_URL}/api/v1/payments/webhooks/saspay/` et copier le `signing_secret`.
4. `.env` : `PAYMENT_PROVIDER=saspay`, `SASPAY_ENV=sandbox`, `SASPAY_SECRET_KEY`, `SASPAY_WEBHOOK_SECRET`. Redémarrer.
- [ ] **G1.** Refaire B1 : `checkout_url` commence par `https://sandbox-checkout.saspay.me/`.
- [ ] **G2.** Payer avec un numéro qui **finit par 0** → contribution `confirmed` (via le webhook ou la page de statut).
- [ ] **G3.** Numéro qui **finit par 1** → `failed`.
- [ ] **G4.** `GET /api/v1/admin/webhook-events/` → événements reçus avec `signature_valid: true`, `processed: true`.
- [ ] **G5.** Noter les codes réseau renvoyés (champ `network` dans `GET /admin/contributions/{id}/` → `payments`) pour confirmer Orange / MTN / Moov / Wave en Côte d'Ivoire.

Si G1 échoue avec une erreur `401`/`403` : vérifier la clé et sa portée. Si G2 reste `pending` : vérifier que le webhook atteint bien le serveur (`webhook-events`) et lancer `python manage.py sync_payments`.
