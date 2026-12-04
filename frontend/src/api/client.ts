export const FUELS = ["Gazole", "E10", "SP98", "SP95", "E85", "GPLc"] as const;
export type Fuel = (typeof FUELS)[number];

export interface Station {
  id: number;
  address: string;
  city: string;
  postal_code: string;
  is_highway: boolean;
  latitude: number;
  longitude: number;
}

export interface NearbyStation extends Station {
  distance_m: number;
  price: number;
  updated_at: string;
}

export interface FuelPrice {
  fuel: Fuel;
  price: number;
  updated_at: string;
}

export interface StationDetail extends Station {
  prices: FuelPrice[];
}

export interface PricePoint {
  price: number;
  updated_at: string;
}

export interface Trend {
  fuel: Fuel;
  days: number;
  current_price: number;
  reference_price: number;
  change: number;
  direction: "up" | "down" | "stable";
}

export interface DayOfWeekPrice {
  day: number;
  day_name: string;
  avg_price: number;
}

export interface BestDay {
  fuel: Fuel;
  weeks: number;
  best_day: DayOfWeekPrice;
  days: DayOfWeekPrice[];
}

export interface AlertCreate {
  fuel: Fuel;
  threshold: number;
  latitude: number;
  longitude: number;
  radius_m: number;
  channel: "telegram" | "email";
  target: string;
}

export interface AlertCreated extends AlertCreate {
  id: number;
  manage_token: string;
}

// ---------------------------------------------------------------------------

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

const BASE_URL = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    throw new ApiError(response.status, await errorMessage(response));
  }
  return response.json() as Promise<T>;
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json();
    // FastAPI renvoie soit detail: "texte", soit detail: [{ msg }, ...] (erreurs 422)
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail
        .map((error: { msg: string }) => error.msg.replace(/^Value error, /, ""))
        .join(" · ");
    }
  } catch {
    // corps de réponse absent ou non JSON
  }
  return `Erreur ${response.status}`;
}

export const api = {
  ready: () => request<{ status: string }>("/ready"),

  nearby: (
    params: { lat: number; lon: number; fuel: Fuel; radiusM: number },
    signal?: AbortSignal,
  ) => {
    const query = new URLSearchParams({
      lat: String(params.lat),
      lon: String(params.lon),
      fuel: params.fuel,
      radius_m: String(params.radiusM),
      limit: "100",
    });
    return request<NearbyStation[]>(`/stations?${query}`, { signal });
  },

  station: (id: number) => request<StationDetail>(`/stations/${id}`),

  history: (id: number, fuel: Fuel, days = 30) =>
    request<PricePoint[]>(`/stations/${id}/history?fuel=${fuel}&days=${days}`),

  trend: (id: number, fuel: Fuel, days = 7) =>
    request<Trend>(`/stations/${id}/trend?fuel=${fuel}&days=${days}`),

  bestDay: (id: number, fuel: Fuel, weeks = 8) =>
    request<BestDay>(`/stations/${id}/best-day?fuel=${fuel}&weeks=${weeks}`),

  createAlert: (alert: AlertCreate) =>
    request<AlertCreated>("/alerts", { method: "POST", body: JSON.stringify(alert) }),
};

export async function geocode(
  query: string,
): Promise<{ label: string; lat: number; lon: number } | null> {
  const url = `https://data.geopf.fr/geocodage/search?${new URLSearchParams({ q: query, limit: "1" })}`;
  const response = await fetch(url);
  if (!response.ok) return null;
  const data = await response.json();
  const feature = data.features?.[0];
  if (!feature) return null;
  const [lon, lat] = feature.geometry.coordinates; // GeoJSON : [longitude, latitude] !
  return { label: feature.properties.label, lat, lon };
}