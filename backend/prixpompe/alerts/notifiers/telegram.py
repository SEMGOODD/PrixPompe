"""Envoi d'un message via l'API Bot de Telegram."""

import httpx

from prixpompe.alerts.notifiers.errors import DeliveryError, PermanentDeliveryError
from prixpompe.config import get_settings


def send_telegram(chat_id: str, subject: str, text: str) -> None:
    settings = get_settings()
    if settings.telegram_bot_token is None:
        raise DeliveryError("TELEGRAM_BOT_TOKEN n'est pas configuré")

    # Attention : Telegram impose le token DANS l'URL -> cette URL ne doit jamais être loguée
    token = settings.telegram_bot_token.get_secret_value()
    url = f"{settings.telegram_api_base}/bot{token}/sendMessage"

    try:
        response = httpx.post(
            url,
            json={"chat_id": chat_id, "text": f"{subject}\n\n{text}"},
            timeout=10,
        )
    except httpx.HTTPError as exc:
        raise DeliveryError(f"Telegram injoignable ({type(exc).__name__})") from None

    if response.status_code == 200:
        return

    description = response.json().get("description", "") if response.content else ""
    if response.status_code in (400, 403):
        raise PermanentDeliveryError(f"Telegram {response.status_code} : {description}")
    raise DeliveryError(f"Telegram {response.status_code} : {description}")
