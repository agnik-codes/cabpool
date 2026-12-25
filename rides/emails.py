import logging

from django.core.mail import EmailMessage
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)

# Made-up students from load_sample_data. Nobody can receive mail at this domain.
SAMPLE_DOMAIN = "@example.com"


def email_passengers(cab, passengers):
    """Email every passenger their cab details. Returns the addresses that failed."""
    failed = []
    for ride in passengers:
        if ride.student.email.endswith(SAMPLE_DOMAIN):
            continue
        body = render_to_string(
            "rides/dispatch_email.txt",
            {
                "ride": ride,
                "cab": cab,
                "cabmates": [mate for mate in passengers if mate.pk != ride.pk],
            },
        )
        message = EmailMessage(
            subject=f"Your cab to {cab.destination.name} is confirmed",
            body=body,
            to=[ride.student.email],
        )
        try:
            message.send()
        except OSError:
            # One bad address must not stop the other passengers' emails.
            logger.exception("Dispatch email failed for request %s", ride.pk)
            failed.append(ride.student.email)
    return failed
