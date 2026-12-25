import json
from urllib.request import Request, urlopen

from django.core.mail.backends.base import BaseEmailBackend

API_URL = "https://api.brevo.com/v3/smtp/email"


class BrevoEmailBackend(BaseEmailBackend):
    """Send email through Brevo's web API, because free hosts block SMTP."""

    def __init__(self, api_key, **kwargs):
        super().__init__(**kwargs)
        self.api_key = api_key

    def send_messages(self, email_messages):
        for message in email_messages:
            data = {
                "sender": {"name": "CabPool", "email": message.from_email},
                "to": [{"email": address} for address in message.to],
                "subject": message.subject,
                "textContent": message.body,
            }
            request = Request(
                API_URL,
                data=json.dumps(data).encode(),
                headers={"api-key": self.api_key, "Content-Type": "application/json"},
            )
            # A refused email raises HTTPError, which is a kind of OSError.
            with urlopen(request, timeout=10):
                pass
        return len(email_messages)
