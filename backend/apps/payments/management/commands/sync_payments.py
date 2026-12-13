from django.core.management.base import BaseCommand

from apps.payments.services import expire_stale_payments


class Command(BaseCommand):
    help = "Revérifie les paiements en attente auprès du prestataire et expire ceux de plus de 24 h (à planifier toutes les 10 min)."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=24)

    def handle(self, *args, **opts):
        n = expire_stale_payments(opts["hours"])
        self.stdout.write(self.style.SUCCESS(f"{n} paiement(s) mis à jour."))
