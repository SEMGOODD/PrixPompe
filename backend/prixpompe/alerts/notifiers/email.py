"""Envoi d'un email via SMTP."""

import smtplib
from email.message import EmailMessage

from prixpompe.alerts.notifiers.errors import DeliveryError, PermanentDeliveryError
from prixpompe.config import get_settings


def send_email(to: str, subject: str, text: str) -> None:
    settings = get_settings()

    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_starttls:
                smtp.starttls()
            if settings.smtp_user and settings.smtp_password:
                smtp.login(settings.smtp_user, settings.smtp_password.get_secret_value())
            smtp.send_message(message)
    except smtplib.SMTPRecipientsRefused as exc:
        raise PermanentDeliveryError(f"adresse refusée par le serveur : {exc}") from exc
    except (smtplib.SMTPException, OSError) as exc:
        raise DeliveryError(f"SMTP indisponible : {exc}") from exc
