import pytest


@pytest.fixture(autouse=True)
def _sans_double_verification(settings):
    """La double vérification BN est testée dans apps/securite ; ailleurs elle gênerait."""
    settings.DOUBLE_VERIFICATION_BN = False


@pytest.fixture(autouse=True)
def _cache_vide():
    """Le cache (limites d'envoi, d'essais…) ne passe pas d'un test à l'autre."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()
