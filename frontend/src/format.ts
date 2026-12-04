const priceFormat = new Intl.NumberFormat("fr-FR", {
  minimumFractionDigits: 3,
  maximumFractionDigits: 3,
});

export function formatPrice(price: number): string {
  return `${priceFormat.format(price)} €`;
}

export function formatDistance(meters: number): string {
  if (meters < 1000) return `${meters} m`;
  return `${(meters / 1000).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} km`;
}

// style "short" : "il y a 13 h" plutôt que "il y a 13 heures"
const relativeFormat = new Intl.RelativeTimeFormat("fr", { numeric: "auto", style: "short" });

export function timeAgo(isoDate: string): string {
  const minutes = Math.round((Date.now() - new Date(isoDate).getTime()) / 60_000);
  if (minutes < 60) return relativeFormat.format(-minutes, "minute");
  const hours = Math.round(minutes / 60);
  if (hours < 48) return relativeFormat.format(-hours, "hour");
  return relativeFormat.format(-Math.round(hours / 24), "day");
}

// Le flux mélange "36 Quai de la Rapée" et "181, BOULEVARD VINCENT AURIOL" : on harmonise
export function titleCase(text: string): string {
  if (text !== text.toUpperCase()) return text; // déjà en casse mixte : on n'y touche pas
  return text.toLowerCase().replace(/(^|[\s'’-])(\p{L})/gu, (_, sep, letter) => sep + letter.toUpperCase());
}

// Même règle que le moteur d'alertes : un prix de plus de 3 jours est "ancien"
export function isStale(isoDate: string, days = 3): boolean {
  return Date.now() - new Date(isoDate).getTime() > days * 86_400_000;
}

// Classe un prix dans le tiers bas / moyen / haut des prix affichés
export type Tier = "low" | "mid" | "high";

export function priceTier(price: number, min: number, max: number): Tier {
  if (max === min) return "low";
  const ratio = (price - min) / (max - min);
  return ratio < 1 / 3 ? "low" : ratio < 2 / 3 ? "mid" : "high";
}