from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings


def configured_provider_ids() -> list[str]:
    """Providers with OAuth client credentials in the environment; the others are hidden and can't be started."""
    return sorted(
        provider_id
        for provider_id, provider_settings in settings.SOCIALACCOUNT_PROVIDERS.items()
        if provider_settings.get("APP", {}).get("client_id")
    )


class ConfiguredProvidersAdapter(DefaultSocialAccountAdapter):
    def list_apps(self, request, provider=None, client_id=None):
        return [
            social_app
            for social_app in super().list_apps(request, provider=provider, client_id=client_id)
            if social_app.client_id
        ]
