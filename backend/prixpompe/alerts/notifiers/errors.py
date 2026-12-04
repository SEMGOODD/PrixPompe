"""Erreurs d'envoi communes à tous les canaux de notification."""


class DeliveryError(Exception):
    """Envoi impossible pour l'instant (réseau, serveur indisponible...) : on réessaiera."""


class PermanentDeliveryError(DeliveryError):
    """Le destinataire ne pourra jamais recevoir (bot bloqué, chat inexistant...)."""
