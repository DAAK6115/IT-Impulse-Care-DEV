"""Vérification rapide d'un backend lancé (mode dev : PAYMENT_PROVIDER=mock, DEBUG=True, seed effectué).

    python scripts/smoke_test.py                 # contre http://localhost:8000
    python scripts/smoke_test.py http://autre:8000

Chaque ligne affiche OK ou ECHEC. Ce script NE remplace PAS les tests manuels du fichier TESTS_MANUELS.md :
il automatise le parcours principal pour vérifier en 10 secondes que tout répond.
"""
import sys

import requests

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
API = f"{BASE}/api/v1"
results = []


def check(label, cond, detail=""):
    results.append(cond)
    print(f"[{'OK' if cond else 'ECHEC'}] {label}" + (f"  -> {detail}" if not cond and detail else ""))
    return cond


def main():
    r = requests.get(f"{API}/health/", timeout=5)
    if not check("Serveur joignable (/health/)", r.status_code == 200, r.text):
        return
    check("Documentation Swagger (/api/docs/)", requests.get(f"{BASE}/api/docs/").status_code == 200)

    camps = requests.get(f"{API}/campaigns/").json()["results"]
    check("2 campagnes publiques (seed)", len(camps) >= 2, camps)
    slug = camps[0]["slug"]
    before = requests.get(f"{API}/campaigns/{slug}/").json()["collected_amount"]

    # Contribution + paiement simulé
    r = requests.post(f"{API}/contributions/", json={
        "campaign": slug, "donor_type": "individual", "first_name": "Smoke", "last_name": "Test",
        "email": "smoke@example.com", "amount": 1000, "public_name_consent": True})
    if not check("Création d'une contribution (201)", r.status_code == 201, r.text):
        return
    c = r.json()
    status_url = f"{API}/contributions/{c['reference']}/status/?token={c['access_token']}"
    check("Contribution en attente avant paiement", requests.get(status_url).json()["status"] == "pending")
    mid = requests.get(f"{API}/campaigns/{slug}/").json()["collected_amount"]
    check("Compteur inchangé tant que non payé", mid == before, f"{before} -> {mid}")

    pay_url = c["payment"]["checkout_url"]
    requests.post(pay_url, data={"result": "success", "network": "wave_ci"})
    st = requests.get(status_url).json()
    check("Contribution confirmée après paiement", st["status"] == "confirmed", st)
    after = requests.get(f"{API}/campaigns/{slug}/").json()["collected_amount"]
    check("Compteur augmenté de 1 000 FCFA", after == before + 1000, f"{before} -> {after}")
    card = requests.get(f"{API}/contributions/{c['reference']}/card/?token={c['access_token']}")
    check("Carte de remerciement PDF", card.headers.get("Content-Type") == "application/pdf")
    check("Statut refusé sans jeton", requests.get(f"{API}/contributions/{c['reference']}/status/").status_code == 404)

    # Espace personnel
    code = requests.post(f"{API}/auth/otp/request/", json={"identifier": "smoke@example.com"}).json().get("debug_code")
    if check("Code OTP reçu (debug_code)", bool(code), "OTP_DEBUG_ECHO doit être True en dev"):
        tok = requests.post(f"{API}/auth/otp/verify/", json={"identifier": "smoke@example.com", "code": code}).json()
        h = {"Authorization": f"Bearer {tok['access']}"}
        summary = requests.get(f"{API}/me/summary/", headers=h).json()
        check("Espace personnel : cumul >= 1 000", summary.get("total_amount", 0) >= 1000, summary)
        pdf = requests.get(f"{API}/me/certificate/pdf/", headers=h)
        check("Attestation PDF téléchargeable", pdf.status_code == 200 and pdf.content[:4] == b"%PDF")

    # Administration
    r = requests.post(f"{API}/auth/admin/login/", json={"email": "finance@ouicare.test", "password": "Finance@2026!"})
    if check("Connexion admin finances", r.status_code == 200, r.text):
        h = {"Authorization": f"Bearer {r.json()['access']}"}
        rep = requests.get(f"{API}/admin/reports/summary/", headers=h)
        check("Rapport financier", rep.status_code == 200 and "totals" in rep.json())
        check("Journal réservé au super admin (403)", requests.get(f"{API}/admin/audit-logs/", headers=h).status_code == 403)
    check("Admin refusé sans jeton (401)", requests.get(f"{API}/admin/contributions/").status_code == 401)

    ok = sum(results)
    print(f"\n{ok}/{len(results)} vérifications réussies.")
    sys.exit(0 if ok == len(results) else 1)


if __name__ == "__main__":
    main()
