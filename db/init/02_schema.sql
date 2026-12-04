-- =========================================================
-- 1. STATIONS : une ligne par station-service
-- =========================================================
CREATE TABLE stations (
    id          BIGINT PRIMARY KEY,
    address     TEXT,
    city        TEXT,
    postal_code TEXT,
    is_highway  BOOLEAN NOT NULL DEFAULT false,
    location    GEOGRAPHY(Point, 4326) NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Index spatial : indispensable pour "les stations à moins de 5 km de moi"
CREATE INDEX idx_stations_location ON stations USING GIST (location);


-- =========================================================
-- 2. PRICES : l'HISTORIQUE complet
-- =========================================================
CREATE TABLE prices (
    station_id BIGINT      NOT NULL REFERENCES stations (id),
    fuel       TEXT        NOT NULL
               CHECK (fuel IN ('Gazole', 'SP95', 'SP98', 'E10', 'E85', 'GPLc')),
    price      NUMERIC(5, 3) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (station_id, fuel, updated_at)
);


SELECT create_hypertable('prices', by_range('updated_at', INTERVAL '7 days'));


-- =========================================================
-- 3. CURRENT_PRICES
-- =========================================================
CREATE TABLE current_prices (
    station_id BIGINT        NOT NULL REFERENCES stations (id),
    fuel       TEXT          NOT NULL,
    price      NUMERIC(5, 3) NOT NULL,
    updated_at TIMESTAMPTZ   NOT NULL,
    PRIMARY KEY (station_id, fuel)
);


-- =========================================================
-- 4. ALERTS
-- =========================================================
CREATE TABLE alerts (
    id               BIGSERIAL PRIMARY KEY,
    fuel             TEXT          NOT NULL
                     CHECK (fuel IN ('Gazole', 'SP95', 'SP98', 'E10', 'E85', 'GPLc')),
    threshold        NUMERIC(5, 3) NOT NULL,
    location         GEOGRAPHY(Point, 4326) NOT NULL,
    radius_m         INTEGER       NOT NULL CHECK (radius_m BETWEEN 500 AND 50000),
    channel          TEXT          NOT NULL CHECK (channel IN ('telegram', 'email')),
    target           TEXT          NOT NULL,
    token_hash       TEXT          NoT NULL,
    active           BOOLEAN       NOT NULL DEFAULT true,
    last_notified_at TIMESTAMPTZ,
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT now()
);