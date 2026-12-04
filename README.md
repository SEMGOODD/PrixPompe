# ⛽ PrixPompe

**L'historique, les tendances et les alertes que le flux officiel des prix des carburants ne donne pas.**

L'État publie le prix de chaque station-service de France, mis à jour toutes les 10 minutes. Mais ce flux ne contient que le **prix actuel** : il ne dit pas si le prix d'une station est en train de monter, quel jour de la semaine elle est la moins chère, et il ne prévient personne quand le gazole baisse près de chez soi.

PrixPompe comble ce manque : un pipeline relève les ~10 000 stations toutes les 10 minutes, **construit lui-même l'historique**, l'expose via une API et une carte interactive, et **envoie une alerte** (Telegram ou email) quand un prix passe sous le seuil choisi dans une zone.

![Aperçu de PrixPompe](docs/images/apercu.png)

---

## Fonctionnalités

- 🗺️ **Carte interactive** des stations autour d'une adresse, d'une position GPS ou d'un point cliqué, avec un rayon de 2 à 20 km.
- 📈 **Historique des prix** de chaque station, avec une courbe en escalier : un prix reste valable jusqu'au changement suivant.
- 🔺 **Tendance** : le prix monte-t-il ? Il est comparé au prix en vigueur 7 jours plus tôt.
- 📅 **Meilleur jour de la semaine** pour faire le plein dans une station donnée.
- 🔔 **Alertes** : « préviens-moi quand le gazole passe sous 1,75 € à moins de 5 km », par Telegram ou par email.
- 🕒 **Prix anciens signalés** : environ 1 000 prix du flux n'ont pas bougé depuis plus d'un mois. Ils sont marqués comme tels et ne déclenchent jamais d'alerte.

![Détail d'une station : tendance, meilleur jour et historique](docs/images/detail-station.png)

---

## Architecture

```mermaid
flowchart LR
    feed[("Flux officiel<br/>prix-carburants")] -->|toutes les 10 min| worker["Worker<br/>(Python)"]
    worker -->|"COPY + upsert idempotent"| db[("PostgreSQL<br/>PostGIS + TimescaleDB")]
    db --> api["API<br/>(FastAPI)"]
    db --> alerts["Moteur d'alertes<br/>(Python)"]
    alerts -->|Bot API| tg[Telegram]
    alerts -->|SMTP| mail[Email]
    browser((Navigateur)) --> nginx["nginx<br/>React + Leaflet"]
    nginx -->|"/api/*"| api
```

| Composant | Rôle |
|---|---|
| **Worker** | Télécharge le flux (zip XML, ~12 Mo), le valide, puis le charge en base en une transaction. Il ne stocke que les **changements** de prix. |
| **PostgreSQL** | **PostGIS** pour les requêtes géographiques (stations dans un rayon), **TimescaleDB** pour l'historique (hypertable découpée par semaine). |
| **API FastAPI** | Recherche géographique, historique, tendance, meilleur jour, gestion des alertes. |
| **Moteur d'alertes** | Toutes les 10 min, trouve les alertes déclenchées en une requête SQL et envoie les notifications. |
| **Front** | React + TypeScript + Leaflet, servi par nginx, qui relaie aussi `/api` vers l'API (même origine, donc pas de CORS). |

Le worker, l'API et le moteur d'alertes partagent le même code Python et **la même image Docker**, lancée avec trois commandes différentes.

---

## Choix techniques notables

| Problème | Solution retenue |
|---|---|
| ~43 000 lignes à charger toutes les 10 min | `COPY` vers des tables temporaires, puis upserts SQL ensemble, en **une transaction** : 3 s au total, téléchargement compris. |
| Relever toutes les 10 min sans stocker ~6 millions de lignes par jour presque identiques | Clé primaire `(station, carburant, date de mise à jour)` + `ON CONFLICT DO NOTHING` : seuls les **vrais changements** sont stockés, et le chargement est **idempotent**. |
| Un flux tronqué effacerait les prix courants | Garde-fou : le chargement est refusé en dessous de 5 000 stations. |
| « Quel jour est le moins cher ? » à partir de changements irréguliers | Rééchantillonnage quotidien avec `time_bucket_gapfill` + `locf` (TimescaleDB), en heure de Paris. |
| Trouver les stations sous le seuil pour chaque alerte | Une seule requête `CROSS JOIN LATERAL` + index spatial GIST, au lieu d'une requête par alerte (problème N+1). |
| Deux moteurs d'alertes en même temps (mise à jour progressive Kubernetes) | **Verrou consultatif PostgreSQL** (`pg_try_advisory_lock`) : un seul cycle actif à la fois. |
| Telegram en panne ou utilisateur qui a bloqué le bot | Erreurs **temporaires** (réessai au cycle suivant) distinguées des erreurs **permanentes** (alerte désactivée). Livraison « au moins une fois ». |
| Gérer une alerte sans comptes utilisateurs | **Jeton de gestion** aléatoire de 256 bits, affiché une seule fois et stocké uniquement sous forme d'empreinte SHA-256. |
| Le token Telegram est imposé dans l'URL de l'API Bot | Ni l'URL ni les messages d'erreur ne sont journalisés (logger `httpx` réduit au niveau WARNING, chaînage d'exceptions coupé). |
| Arrêts propres sous Docker et Kubernetes | Gestion de SIGTERM dans chaque service, `CMD` en forme *exec* (le processus Python est PID 1). |

---

## Stack technique

| Domaine | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic, psycopg 3 (pool de connexions), httpx |
| Données | PostgreSQL 17, PostGIS 3.7, TimescaleDB 2.32 |
| Front | React 19, TypeScript, Vite, Leaflet, Recharts |
| Qualité | pytest (38 tests unitaires et d'intégration), Ruff, TypeScript strict |
| Conteneurs | Docker multi-stage (images non-root : 176 Mo pour le backend, 61 Mo pour le front), docker-compose, nginx |
| Notifications | API Bot Telegram, SMTP (Mailpit en développement) |

---

## Démarrage rapide

Prérequis : Docker avec Docker Compose.

```bash
git clone <url-du-depot> && cd PrixPompe
cp .env.example .env          # puis choisir un mot de passe (sans caractère spécial)
docker compose up -d --build
```

| Service | URL |
|---|---|
| Application | http://localhost:8080 |
| Documentation de l'API (Swagger) | http://localhost:8000/docs |
| Emails envoyés (Mailpit) | http://localhost:8025 |

Le premier relevé a lieu au démarrage du worker. La carte se remplit après quelques secondes.

**Alertes Telegram (optionnel)** : créez un bot avec [@BotFather](https://t.me/BotFather), ajoutez `TELEGRAM_BOT_TOKEN=...` dans `.env`, puis relancez `docker compose up -d`.

---

## Développement local

```bash
# Base de données et Mailpit seulement
docker compose up -d db mailpit

# Backend
python3 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev]"
python -m prixpompe.worker.main --once      # un relevé
uvicorn prixpompe.api.main:app --reload     # API sur :8000
python -m prixpompe.alerts.main --once      # un cycle d'alertes

# Front (dans un autre terminal), avec un proxy /api vers :8000
cd frontend && npm install && npm run dev   # http://localhost:5173
```

### Tests

```bash
pytest backend                       # tests unitaires seuls (sans base de données)
```

Les tests d'intégration ont besoin d'une base dédiée dont le nom **finit par `_test`**. C'est un garde-fou, car elle est vidée avant chaque test :

```bash
docker compose exec db createdb -U <utilisateur> prixpompe_test
docker compose exec -T db psql -U <utilisateur> -d prixpompe_test < db/init/01_extensions.sql
docker compose exec -T db psql -U <utilisateur> -d prixpompe_test < db/init/02_schema.sql

export TEST_DATABASE_URL=postgresql://<utilisateur>:<mot_de_passe>@localhost:5432/prixpompe_test
pytest backend -v                    # 38 tests
```

---

## API

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/stations?lat=&lon=&fuel=&radius_m=` | Stations dans un rayon, triées par prix |
| `GET` | `/stations/{id}` | Détail d'une station et prix de tous ses carburants |
| `GET` | `/stations/{id}/history?fuel=&days=` | Changements de prix sur la période |
| `GET` | `/stations/{id}/trend?fuel=&days=` | Tendance : hausse, baisse ou stable |
| `GET` | `/stations/{id}/best-day?fuel=&weeks=` | Prix moyen par jour de la semaine |
| `POST` | `/alerts` | Crée une alerte, renvoie un jeton de gestion (affiché une seule fois) |
| `GET` / `DELETE` | `/alerts/{id}` | Consulte ou supprime une alerte (en-tête `X-Alert-Token`) |
| `GET` | `/health` · `/ready` | Sondes *liveness* (processus) et *readiness* (base joignable) |

---

## Structure du projet

```
PrixPompe/
├── backend/
│   ├── prixpompe/
│   │   ├── worker/      # fetcher → parser → loader (relevé du flux)
│   │   ├── api/         # FastAPI : routes, schémas, dépendances
│   │   ├── alerts/      # moteur d'alertes et notifiers (Telegram, email)
│   │   ├── config.py    # configuration par variables d'environnement
│   │   └── db.py        # connexion et pool PostgreSQL
│   ├── tests/           # pytest : unitaires et intégration
│   └── Dockerfile       # une image pour les 3 services Python
├── frontend/            # React + Vite + Leaflet, servi par nginx
├── db/                  # image PostGIS + TimescaleDB, schéma SQL
└── docker-compose.yml   # stack complète
```

---

## Feuille de route

- [x] Pipeline de collecte, historique, API, alertes, front, tests, Docker
- [ ] **Déploiement GitOps** : chart Helm, Argo CD (*app-of-apps*), environnements `dev` et `prod`
- [ ] **CI DevSecOps** (GitHub Actions) : lint, tests, scan Trivy, SBOM avec Syft, signature cosign, déploiement sans `kubectl apply` manuel
- [ ] **Observabilité SRE** : Prometheus et Grafana, SLO (disponibilité 99,5 %, latence p95 < 300 ms), alertes sur le *burn rate*

---

## Données et licences

- Prix des carburants : [flux instantané](https://www.prix-carburants.gouv.fr/rubrique/opendata/) de prix-carburants.gouv.fr, Ministères économiques et financiers, sous **Licence Ouverte v2.0**.
- Fond de carte et géocodage : © IGN / Géoplateforme.
