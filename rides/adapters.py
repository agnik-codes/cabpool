import logging

from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.shortcuts import redirect

logger = logging.getLogger(__name__)

ALLOWED_DOMAIN = "pilani.bits-pilani.ac.in"


class BitsOnlySocialAccountAdapter(DefaultSocialAccountAdapter):
    def pre_social_login(self, request, sociallogin):
        email = (sociallogin.user.email or "").strip().lower()
        data = sociallogin.account.extra_data
        verified = data.get("email_verified", data.get("verified_email", False))

        if not verified or not email.endswith("@" + ALLOWED_DOMAIN):
            messages.error(
                request,
                "Only @pilani.bits-pilani.ac.in Google accounts can sign in.",
            )
            raise ImmediateHttpResponse(redirect("account_login"))

    def on_authentication_error(
        self, request, provider, error=None, exception=None, extra_context=None
    ):
        # The user only sees a general message, so log the real reason for us.
        logger.error("Google sign-in failed: %s %s", error, exception)
