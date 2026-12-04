"""Application FastAPI : point d'entrée de l'API."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request

from prixpompe.api.routes import alerts, prices, stations
from prixpompe.db import create_pool


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    pool = create_pool("prixpompe-api")
    pool.open()
    app.state.pool = pool
    yield
    pool.close()


app = FastAPI(
    title="PrixPompe API",
    description="Historique, tendances et alertes sur les prix des carburants en France",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(stations.router)
app.include_router(prices.router)
app.include_router(alerts.router)


@app.get("/health", tags=["ops"])
def health() -> dict[str, str]:
    """Liveness : le processus répond. Ne dépend PAS de la base."""
    return {"status": "ok"}


@app.get("/ready", tags=["ops"])
def ready(request: Request) -> dict[str, str]:
    """Readiness : l'API peut servir du trafic, donc la base répond."""
    try:
        with request.app.state.pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")
    except Exception as exc:
        raise HTTPException(status_code=503, detail="database unavailable") from exc
    return {"status": "ready"}
