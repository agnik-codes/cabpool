from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.contrib import messages
from django.shortcuts import redirect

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
