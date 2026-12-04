"""Routes : créer, consulter et supprimer une alerte de prix.

Pas de comptes utilisateurs : à la création, on renvoie un jeton secret
(`manage_token`). C'est lui qui prouve qu'on a le droit de gérer l'alerte.
"""

import hashlib
import secrets
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException

from prixpompe.api.deps import Conn
from prixpompe.api.schemas import Alert, AlertCreate, AlertCreated
from prixpompe.config import get_settings

router = APIRouter(prefix="/alerts", tags=["alertes"])

ALERT_COLUMNS = """
    id, fuel, threshold,
    ST_Y(location::geometry) AS latitude,
    ST_X(location::geometry) AS longitude,
    radius_m, channel, target, active, last_notified_at, created_at
"""

AlertToken = Annotated[str, Header(alias="X-Alert-Token", min_length=20)]


def hash_token(token: str) -> str:
    """On ne stocke jamais le jeton lui-même, seulement son empreinte SHA-256."""
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("", response_model=AlertCreated, status_code=201)
def create_alert(alert: AlertCreate, conn: Conn):
    """Crée une alerte. Le `manage_token` renvoyé n'est affiché qu'UNE seule fois."""
    token = secrets.token_urlsafe(32)

    with conn.transaction():
        # Anti-abus : nombre limité d'alertes actives par destinataire
        existing = conn.execute(
            "SELECT count(*) AS n FROM alerts WHERE channel = %s AND target = %s AND active",
            (alert.channel, alert.target),
        ).fetchone()["n"]
        if existing >= get_settings().max_alerts_per_target:
            raise HTTPException(status_code=409, detail="Trop d'alertes pour ce destinataire")

        row = conn.execute(
            f"""
            INSERT INTO alerts (fuel, threshold, location, radius_m, channel, target, token_hash)
            VALUES (%(fuel)s, %(threshold)s,
                    ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326)::geography,
                    %(radius_m)s, %(channel)s, %(target)s, %(token_hash)s)
            RETURNING {ALERT_COLUMNS}
            """,
            {
                "fuel": alert.fuel,
                "threshold": alert.threshold,
                "lat": alert.latitude,
                "lon": alert.longitude,
                "radius_m": alert.radius_m,
                "channel": alert.channel,
                "target": alert.target,
                "token_hash": hash_token(token),
            },
        ).fetchone()

    return {**row, "manage_token": token}


@router.get("/{alert_id}", response_model=Alert)
def get_alert(alert_id: int, token: AlertToken, conn: Conn):
    row = conn.execute(
        f"SELECT {ALERT_COLUMNS} FROM alerts WHERE id = %s AND token_hash = %s",
        (alert_id, hash_token(token)),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
    return row


@router.delete("/{alert_id}", status_code=204)
def delete_alert(alert_id: int, token: AlertToken, conn: Conn) -> None:
    with conn.transaction():
        deleted = conn.execute(
            "DELETE FROM alerts WHERE id = %s AND token_hash = %s",
            (alert_id, hash_token(token)),
        ).rowcount
    if deleted == 0:
        raise HTTPException(status_code=404, detail="Alerte introuvable")
