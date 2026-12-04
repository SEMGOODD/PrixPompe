import type { NearbyStation } from "../api/client";
import { formatDistance, formatPrice, isStale, timeAgo, titleCase, type Tier } from "../format";

interface Props {
  stations: NearbyStation[];
  loading: boolean;
  error: string | null;
  tierOf: (price: number) => Tier;
  onSelect: (id: number) => void;
}

export default function StationList({ stations, loading, error, tierOf, onSelect }: Props) {
  if (error) return <p className="empty empty--error">{error}</p>;
  if (!loading && stations.length === 0) {
    return <p className="empty">Aucune station dans cette zone. Agrandissez le rayon.</p>;
  }

  return (
    <div className={`table ${loading ? "table--loading" : ""}`}>
      <div className="table__head">
        <span>#</span>
        <span>Station</span>
        <span>Distance</span>
        <span>Prix</span>
        <span>Mise à jour</span>
      </div>

      {stations.map((station, index) => (
        <button key={station.id} className="table__row" onClick={() => onSelect(station.id)}>
          <span className="rank">{String(index + 1).padStart(2, "0")}</span>
          <span className="station-name">
            <strong>{titleCase(station.address)}</strong>
            <small>
              {station.postal_code} {titleCase(station.city)}
              {station.is_highway && <em className="badge badge--cyan">Autoroute</em>}
            </small>
          </span>
          <span className="mono">{formatDistance(station.distance_m)}</span>
          <span>
            <span className={`badge badge--${tierOf(station.price)}`}>
              {formatPrice(station.price)}
            </span>
          </span>
          <span className="mono muted">
            {isStale(station.updated_at) ? (
              <span className="badge badge--amber">Ancien</span>
            ) : (
              timeAgo(station.updated_at)
            )}
          </span>
        </button>
      ))}
    </div>
  );
}