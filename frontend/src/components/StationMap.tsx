import L from "leaflet";
import { useEffect } from "react";
import {
  Circle,
  CircleMarker,
  MapContainer,
  Marker,
  TileLayer,
  useMap,
  useMapEvents,
} from "react-leaflet";

import type { NearbyStation } from "../api/client";
import { formatPrice, type Tier } from "../format";

interface Props {
  center: { lat: number; lon: number };
  radiusM: number;
  stations: NearbyStation[];
  selectedId: number | null;
  tierOf: (price: number) => Tier;
  onSelect: (id: number) => void;
  onMove: (lat: number, lon: number) => void;
}

// Au-delà, les étiquettes se chevauchent : les autres stations sont de simples points
const LABELED_COUNT = 10;

const TIER_COLORS: Record<Tier, string> = { low: "#00f5a0", mid: "#00d9f5", high: "#8494a5" };

// Marqueur = étiquette HTML avec le prix (L.divIcon), stylée en CSS
function priceIcon(price: number, tier: Tier, selected: boolean) {
  return L.divIcon({
    className: "", // retire le style par défaut de Leaflet (carré blanc)
    iconSize: [0, 0], // le positionnement est géré en CSS (classe .pin)
    html: `<div class="pin pin--${tier}${selected ? " pin--selected" : ""}">${formatPrice(price)}</div>`,
  });
}

// Recadre la carte quand la zone de recherche change
function FitToArea({ lat, lon, radiusM }: { lat: number; lon: number; radiusM: number }) {
  const map = useMap();
  useEffect(() => {
    map.flyToBounds(L.latLng(lat, lon).toBounds(radiusM * 2), { duration: 0.8 });
  }, [map, lat, lon, radiusM]);
  return null;
}

// Un clic sur la carte déplace le centre de recherche
function ClickToMove({ onMove }: { onMove: Props["onMove"] }) {
  useMapEvents({ click: (event) => onMove(event.latlng.lat, event.latlng.lng) });
  return null;
}

export default function StationMap(props: Props) {
  const { center, radiusM, stations, selectedId, tierOf, onSelect, onMove } = props;

  return (
    <MapContainer
      center={[center.lat, center.lon]}
      zoom={13}
      className="map"
      zoomControl={false}
    >
      {/* Plan IGN (Géoplateforme) : gratuit, sans clé, assombri en CSS (.map .leaflet-tile-pane) */}
      <TileLayer
        url="https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&FORMAT=image/png&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}"
        attribution='&copy; <a href="https://geoservices.ign.fr/">IGN-F / Géoplateforme</a>'
        maxZoom={19}
      />
      <FitToArea lat={center.lat} lon={center.lon} radiusM={radiusM} />
      <ClickToMove onMove={onMove} />

      <Circle
        center={[center.lat, center.lon]}
        radius={radiusM}
        pathOptions={{ color: "#00d9f5", weight: 1, dashArray: "4 6", fillOpacity: 0.04 }}
      />
      <CircleMarker
        center={[center.lat, center.lon]}
        radius={6}
        pathOptions={{ color: "#070b10", weight: 3, fillColor: "#00d9f5", fillOpacity: 1 }}
      />

      {/* Les stations arrivent triées par prix : les premières sont les moins chères */}
      {stations.map((station, index) => {
        const selected = station.id === selectedId;
        const tier = tierOf(station.price);
        const onClick = { click: () => onSelect(station.id) };

        return index < LABELED_COUNT || selected ? (
          <Marker
            key={station.id}
            position={[station.latitude, station.longitude]}
            icon={priceIcon(station.price, tier, selected)}
            zIndexOffset={selected ? 1000 : LABELED_COUNT - index}
            eventHandlers={onClick}
          />
        ) : (
          <CircleMarker
            key={station.id}
            center={[station.latitude, station.longitude]}
            radius={4}
            pathOptions={{ color: TIER_COLORS[tier], weight: 1, fillOpacity: 0.6 }}
            eventHandlers={onClick}
          />
        );
      })}
    </MapContainer>
  );
}