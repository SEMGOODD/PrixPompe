import { lazy, Suspense, useEffect, useMemo, useState } from "react";

import { api, FUELS, type Fuel, type NearbyStation } from "./api/client";
import AlertForm from "./components/AlertForm";
import Header from "./components/Header";
import StationList from "./components/StationList";
import StationMap from "./components/StationMap";
import { formatPrice, priceTier } from "./format";

const StationDetail = lazy(() => import("./components/StationDetail"));

interface Center {
  lat: number;
  lon: number;
  label: string;
}

const DEFAULT_CENTER: Center = { lat: 48.8566, lon: 2.3522, label: "Paris" };
const RADII = [2_000, 5_000, 10_000, 20_000];

export default function App() {
  const [center, setCenter] = useState<Center>(DEFAULT_CENTER);
  const [fuel, setFuel] = useState<Fuel>("Gazole");
  const [radiusM, setRadiusM] = useState(5_000);
  const [stations, setStations] = useState<NearbyStation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [alertOpen, setAlertOpen] = useState(false);

  // Recharge les stations à chaque changement de zone ou de carburant
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    api
      .nearby({ lat: center.lat, lon: center.lon, fuel, radiusM }, controller.signal)
      .then(setStations)
      .catch((err: Error) => {
        if (!controller.signal.aborted) setError(err.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    // Si la zone change avant la réponse, on annule la requête devenue inutile
    return () => controller.abort();
  }, [center, fuel, radiusM]);

  const stats = useMemo(() => {
    if (stations.length === 0) return null;
    const prices = stations.map((station) => station.price);
    return {
      count: stations.length,
      min: Math.min(...prices),
      avg: prices.reduce((sum, price) => sum + price, 0) / prices.length,
      max: Math.max(...prices),
    };
  }, [stations]);

  const tierOf = (price: number) => priceTier(price, stats?.min ?? price, stats?.max ?? price);

  function moveTo(next: Center) {
    setCenter(next);
    setSelectedId(null);
  }

  function locateMe() {
    navigator.geolocation.getCurrentPosition(
      (position) =>
        moveTo({
          lat: position.coords.latitude,
          lon: position.coords.longitude,
          label: "ma position",
        }),
      () => setError("Géolocalisation refusée ou indisponible"),
    );
  }

  return (
    <div className="app">
      <Header onLocate={moveTo} />

      <section className="toolbar">
        <div className="pills" role="group" aria-label="Carburant">
          {FUELS.map((option) => (
            <button
              key={option}
              className={`pill ${fuel === option ? "pill--active" : ""}`}
              onClick={() => setFuel(option)}
            >
              {option}
            </button>
          ))}
        </div>
        <div className="pills" role="group" aria-label="Rayon">
          {RADII.map((radius) => (
            <button
              key={radius}
              className={`pill ${radiusM === radius ? "pill--active" : ""}`}
              onClick={() => setRadiusM(radius)}
            >
              {radius / 1000} km
            </button>
          ))}
        </div>
        <div className="toolbar__actions">
          <button className="btn" onClick={locateMe}>
            ◎ Me localiser
          </button>
          <button className="btn btn--primary" onClick={() => setAlertOpen(true)}>
            + Nouvelle alerte
          </button>
        </div>
      </section>

      <section className="stats">
        <Stat label={`Stations · ${center.label}`} value={stats ? String(stats.count) : "—"} />
        <Stat label="Moins cher" value={stats ? formatPrice(stats.min) : "—"} accent />
        <Stat label="Prix moyen" value={stats ? formatPrice(stats.avg) : "—"} />
        <Stat label="Plus cher" value={stats ? formatPrice(stats.max) : "—"} />
      </section>

      <main className="grid">
        <div className="card card--map">
          <StationMap
            center={center}
            radiusM={radiusM}
            stations={stations}
            selectedId={selectedId}
            tierOf={tierOf}
            onSelect={setSelectedId}
            onMove={(lat, lon) => moveTo({ lat, lon, label: "point choisi" })}
          />
          <span className="map-hint">Cliquez sur la carte pour déplacer la zone</span>
        </div>

        <div className="card card--panel">
          {selectedId === null ? (
            <StationList
              stations={stations}
              loading={loading}
              error={error}
              tierOf={tierOf}
              onSelect={setSelectedId}
            />
          ) : (
            <Suspense fallback={<p className="empty">Chargement…</p>}>
              <StationDetail
                stationId={selectedId}
                fuel={fuel}
                onBack={() => setSelectedId(null)}
              />
            </Suspense>
          )}
        </div>
      </main>

      {alertOpen && (
        <AlertForm
          center={center}
          fuel={fuel}
          radiusM={radiusM}
          suggestedThreshold={stats ? Math.floor((stats.min - 0.01) * 1000) / 1000 : null}
          onClose={() => setAlertOpen(false)}
        />
      )}
    </div>
  );
}

function Stat({ label, value, accent = false }: { label: string; value: string; accent?: boolean }) {
  return (
    <div className="stat">
      <span className="label">{label}</span>
      <strong className={accent ? "gradient-text" : ""}>{value}</strong>
    </div>
  );
}