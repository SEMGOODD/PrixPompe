import { useEffect, useState } from "react";

import {
  api,
  type BestDay,
  type Fuel,
  type PricePoint,
  type StationDetail as Detail,
  type Trend,
} from "../api/client";
import { formatPrice, timeAgo, titleCase } from "../format";
import PriceChart from "./PriceChart";

interface Props {
  stationId: number;
  fuel: Fuel;
  onBack: () => void;
}

interface Data {
  station: Detail;
  history: PricePoint[];
  trend: Trend | null;
  bestDay: BestDay | null;
}

const TREND_LABEL = { up: "▲ En hausse", down: "▼ En baisse", stable: "= Stable" };
const TREND_TIER = { up: "high", down: "low", stable: "mid" };

export default function StationDetail({ stationId, fuel, onBack }: Props) {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false; // évite d'afficher une réponse arrivée après un changement de station
    setData(null);
    setError(null);

    // 4 appels en parallèle. allSettled : un échec (ex. 404 sans historique) n'annule pas les autres
    Promise.allSettled([
      api.station(stationId),
      api.history(stationId, fuel),
      api.trend(stationId, fuel),
      api.bestDay(stationId, fuel),
    ]).then(([station, history, trend, bestDay]) => {
      if (cancelled) return;
      if (station.status === "rejected") {
        setError(station.reason.message);
        return;
      }
      setData({
        station: station.value,
        history: history.status === "fulfilled" ? history.value : [],
        trend: trend.status === "fulfilled" ? trend.value : null,
        bestDay: bestDay.status === "fulfilled" ? bestDay.value : null,
      });
    });

    return () => {
      cancelled = true;
    };
  }, [stationId, fuel]);

  return (
    <div className="detail">
      <button className="btn btn--ghost" onClick={onBack}>
        ← Liste
      </button>

      {error && <p className="empty empty--error">{error}</p>}
      {!data && !error && <p className="empty">Chargement…</p>}

      {data && (
        <>
          <div>
            <h2 className="detail__title">{titleCase(data.station.address)}</h2>
            <p className="muted mono">
              {data.station.postal_code} {titleCase(data.station.city)}
              {data.station.is_highway && " · autoroute"}
            </p>
          </div>

          <div className="chips">
            {data.station.prices.map((price) => (
              <div key={price.fuel} className={`chip ${price.fuel === fuel ? "chip--active" : ""}`}>
                <span className="label">{price.fuel}</span>
                <strong>{formatPrice(price.price)}</strong>
                <small>{timeAgo(price.updated_at)}</small>
              </div>
            ))}
          </div>

          <div className="mini-stats">
            <div className="mini-stat">
              <span className="label">Tendance 7 jours</span>
              {data.trend ? (
                <span className={`badge badge--${TREND_TIER[data.trend.direction]}`}>
                  {TREND_LABEL[data.trend.direction]}
                  {data.trend.change !== 0 &&
                    ` ${data.trend.change > 0 ? "+" : ""}${formatPrice(data.trend.change)}`}
                </span>
              ) : (
                <span className="muted">,</span>
              )}
            </div>
            <div className="mini-stat">
              <span className="label">Jour le moins cher</span>
              {data.bestDay ? (
                <strong className="capitalize">
                  {data.bestDay.best_day.day_name}{" "}
                  <span className="muted mono">{formatPrice(data.bestDay.best_day.avg_price)}</span>
                </strong>
              ) : (
                <span className="muted">,</span>
              )}
            </div>
          </div>

          <div>
            <span className="label">{fuel} · 30 derniers jours</span>
            <PriceChart points={data.history} />
          </div>
        </>
      )}
    </div>
  );
}