"""Données de démonstration et comptes de test.

    python manage.py seed           # crée/complète les données
    python manage.py seed --reset   # vide les données métier puis recrée tout
"""
from datetime import date, datetime

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Role, User
from apps.campaigns.models import Campaign, Category, Milestone, NewsPost
from apps.campaigns.services import refresh_milestones
from apps.contributions.models import Contribution, Nomination
from apps.core.models import Partner, TeamMember, TimelineEvent
from apps.reports.models import Expense

ADMINS = [
    ("admin@ouicare.test", "Admin@2026!", Role.SUPER_ADMIN, "Awa", "Koné"),
    ("finance@ouicare.test", "Finance@2026!", Role.FINANCE, "Yao", "Kouassi"),
    ("contenu@ouicare.test", "Contenu@2026!", Role.CONTENT, "Mariam", "Traoré"),
    ("lecteur@ouicare.test", "Lecteur@2026!", Role.VIEWER, "Serge", "N'Guessan"),
]

CAMPAIGNS = [
    {
        "slug": "noel-des-demunis-sakassou",
        "title": "Noël des Démunis",
        "location": "Sakassou",
        "category": Category.SOLIDARITY,
        "summary": "Offrir un moment de joie et de partage aux personnes dans le besoin.",
        "description": "Une journée de fête de Noël pour les enfants de Sakassou : jeux, goûter, cadeaux et dons matériels.",
        "needs": "Jeux d'extérieur, goûter, repas, cadeaux, fournitures.",
        "beneficiaries_count": None,
        "goal_amount": 1_000_000,
        "event_date": date(2026, 12, 24),
        "is_featured": True,
        "display_order": 1,
        "milestones": [
            (250_000, "Toboggan", "Installation d'un toboggan pour la journée."),
            (500_000, "Trampoline", "Location d'un trampoline sécurisé."),
            (700_000, "Jeux supplémentaires", "Jeux de société et d'extérieur."),
            (850_000, "Restauration et goûter améliorés", "Repas et goûter pour tous les enfants."),
            (1_000_000, "Extension des dons matériels", "Kits et cadeaux supplémentaires."),
        ],
    },
    {
        "slug": "reussite-scolaire-touzoubo",
        "title": "Soutenir la réussite scolaire des élèves de Touzoubo",
        "location": "Touzoubo",
        "category": Category.EDUCATION,
        "summary": "Appuyer la scolarité et les conditions d'apprentissage des élèves.",
        "description": "Fournitures, manuels et équipements pour l'école de Touzoubo.",
        "needs": "Kits scolaires, manuels, tables-bancs, coin lecture.",
        "beneficiaries_count": 150,
        "goal_amount": 862_000,
        "event_date": date(2026, 12, 20),
        "is_featured": True,
        "display_order": 2,
        "milestones": [
            (200_000, "Kits scolaires", "Un kit par élève."),
            (450_000, "Manuels scolaires", "Manuels de lecture et de calcul."),
            (650_000, "Tables-bancs", "Remplacement des tables-bancs abîmés."),
            (862_000, "Coin bibliothèque", "Étagères et livres pour la classe."),
        ],
    },
]


def dt(day, hour=10):
    return timezone.make_aware(datetime(2026, 12, day, hour, 0))


class Command(BaseCommand):
    help = "Crée les comptes de test et des données de démonstration."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Supprime les données métier avant de recréer")

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["reset"]:
            from apps.payments.models import Payment
            Payment.objects.all().delete()
            Expense.objects.all().delete()
            Nomination.objects.all().delete()
            Contribution.objects.all().delete()
            Campaign.objects.all().delete()
            for m in (TeamMember, Partner, TimelineEvent):
                m.objects.all().delete()
            self.stdout.write("Données métier supprimées.")

        for email, pwd, role, fn, ln in ADMINS:
            u, _ = User.objects.get_or_create(email=email, defaults={"first_name": fn, "last_name": ln})
            u.role, u.is_staff, u.is_superuser = role, True, role == Role.SUPER_ADMIN
            u.set_password(pwd)
            u.save()

        contributor, _ = User.objects.get_or_create(
            email="aminata@example.com",
            defaults={"first_name": "Aminata", "last_name": "Kouamé", "phone": "+2250700000001"},
        )
        contributor.set_unusable_password()
        contributor.save()

        camps = {}
        for data in CAMPAIGNS:
            data = dict(data)
            milestones = data.pop("milestones")
            slug = data.pop("slug")
            c, _ = Campaign.objects.update_or_create(slug=slug, defaults={**data, "status": Campaign.Status.PUBLISHED})
            for thr, title, desc in milestones:
                Milestone.objects.get_or_create(campaign=c, threshold_amount=thr, defaults={"title": title, "description": desc})
            camps[slug] = c
        sak, tou = camps["noel-des-demunis-sakassou"], camps["reussite-scolaire-touzoubo"]

        if not Contribution.objects.exists():
            CONF = Contribution.Status.CONFIRMED
            rows = [
                # Exemple du cahier des charges : 200 + 300 + 1 000 = 1 500 FCFA sur Sakassou
                dict(campaign=sak, user=contributor, first_name="Aminata", last_name="Kouamé", email="aminata@example.com",
                     amount=200, payment_method="wave", day=2),
                dict(campaign=sak, user=contributor, first_name="Aminata", last_name="Kouamé", email="aminata@example.com",
                     amount=300, payment_method="orange_money", day=3),
                dict(campaign=sak, user=contributor, first_name="Aminata", last_name="Kouamé", email="aminata@example.com",
                     amount=1000, payment_method="mtn_momo", day=5),
                dict(campaign=tou, user=contributor, first_name="Aminata", last_name="Kouamé", email="aminata@example.com",
                     amount=2500, payment_method="wave", day=6),
                dict(campaign=sak, donor_type="business", organization_name="Boutique Akwaba", email="contact@akwaba.test",
                     amount=250_000, payment_method="bank_transfer", day=4, public_name_consent=True),
                dict(campaign=sak, first_name="Koffi", last_name="Yao", email="koffi@example.com", amount=25_000,
                     payment_method="orange_money", day=6, public_name_consent=True),
                dict(campaign=tou, donor_type="association", organization_name="Club des Jeunes de Bouaké",
                     email="club@example.com", amount=150_000, payment_method="moov_money", day=7),
                dict(campaign=tou, donor_type="anonymous", amount=60_000, payment_method="wave", day=8),
            ]
            for r in rows:
                day = r.pop("day")
                c = Contribution.objects.create(status=CONF, confirmed_at=dt(day), **r)
                Contribution.objects.filter(pk=c.pk).update(created_at=dt(day))
            # Un don physique en attente de vérification + un don matériel
            fin = User.objects.get(email="finance@ouicare.test")
            Contribution.objects.create(campaign=sak, channel="physical", payment_method="cash", amount=5000,
                                        first_name="Ibrahim", last_name="Diallo", received_at=date(2026, 12, 9),
                                        proof_reference="RECU-0001", recorded_by=fin)
            Contribution.objects.create(campaign=sak, kind="material", payment_method="in_kind", amount=0,
                                        first_name="Fatou", last_name="Bamba", phone="+2250500000002",
                                        material_description="20 ballons et 2 cartons de jouets")
            Nomination.objects.create(campaign=sak, nominator_name="Aminata K.", nominee_name="Paul",
                                      nominee_email="paul@example.com", message="À ton tour !")
            Expense.objects.create(campaign=sak, label="Acompte location toboggan", amount=80_000,
                                   spent_on=date(2026, 12, 9), supplier="Fun Events CI", proof_reference="FAC-2026-12")

        for c in camps.values():
            refresh_milestones(c)

        if not NewsPost.objects.exists():
            NewsPost.objects.create(campaign=sak, kind=NewsPost.Kind.MILESTONE, title="Premier palier débloqué : le toboggan !",
                                    body="Grâce à vous, le toboggan est financé.", is_published=True, published_at=timezone.now())
            NewsPost.objects.create(campaign=tou, kind=NewsPost.Kind.PREPARATION, title="Recensement des besoins à Touzoubo",
                                    body="L'équipe a rencontré la direction de l'école.", is_published=True, published_at=timezone.now())

        if not TimelineEvent.objects.exists():
            TimelineEvent.objects.create(date=date(2025, 12, 22), title="Impulxe voit le jour")
            TimelineEvent.objects.create(date=date(2026, 5, 16), title="LaZone – Édition 1")
            TimelineEvent.objects.create(date=date(2026, 8, 8), title="LaZone – Édition 2")
            TeamMember.objects.create(name="Équipe Impulxe", role="Organisation", display_order=1)
            Partner.objects.create(name="Association partenaire (exemple)", location="Sakassou")

        self.stdout.write(self.style.SUCCESS("Seed terminé."))
        self.stdout.write("Administrateurs (e-mail / mot de passe) :")
        for email, pwd, role, *_ in ADMINS:
            self.stdout.write(f"  {role:<12} {email} / {pwd}")
        self.stdout.write("Contributeur (connexion par code OTP) : aminata@example.com")
