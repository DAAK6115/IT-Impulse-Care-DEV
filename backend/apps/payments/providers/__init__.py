from django.conf import settings

from .base import PaymentProvider, ProviderError  # noqa: F401


def get_provider(name: str | None = None) -> PaymentProvider:
    name = name or settings.PAYMENT_PROVIDER
    if name == "saspay":
        from .saspay import SasPayProvider
        return SasPayProvider()
    if name == "mock":
        from .mock import MockProvider
        return MockProvider()
    raise ValueError(f"Fournisseur de paiement inconnu : {name}")
