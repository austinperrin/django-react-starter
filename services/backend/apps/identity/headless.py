"""Present project-owned account details in allauth browser responses."""

from dataclasses import replace

from allauth.headless.adapter import DefaultHeadlessAdapter


class HeadlessAdapter(DefaultHeadlessAdapter):
    """Keep the user's chosen email spelling in account payloads."""

    def user_as_dataclass(self, user):
        data = super().user_as_dataclass(user)
        return replace(data, email=user.email, display=user.username or user.email)
