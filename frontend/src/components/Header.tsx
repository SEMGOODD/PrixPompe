import { useEffect, useState, type FormEvent } from "react";

import { api, geocode } from "../api/client";

interface Props {
  onLocate: (place: { label: string; lat: number; lon: number }) => void;
}

export default function Header({ onLocate }: Props) {
  const [query, setQuery] = useState("");
  const [notFound, setNotFound] = useState(false);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  // Vérifie l'API (route /ready) au chargement puis toutes les 30 secondes
  useEffect(() => {
    const check = () =>
      api
        .ready()
        .then(() => setApiOnline(true))
        .catch(() => setApiOnline(false));
    check();
    const timer = setInterval(check, 30_000);
    return () => clearInterval(timer);
  }, []);

  async function handleSearch(event: FormEvent) {
    event.preventDefault(); // pas de rechargement de la page
    if (!query.trim()) return;
    const place = await geocode(query);
    setNotFound(place === null);
    if (place) onLocate(place);
  }

  return (
    <header className="header">
      <h1 className="logo">
        PRIX<span>.</span>POMPE
      </h1>

      <form className="search" onSubmit={handleSearch}>
        <span className="search__icon">⌕</span>
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Une ville, une adresse…"
          aria-label="Rechercher un lieu"
        />
        {notFound && <span className="search__error">Lieu introuvable</span>}
      </form>

      <div className={`status ${apiOnline === false ? "status--down" : ""}`}>
        <span className="status__dot" />
        {apiOnline === null ? "Connexion…" : apiOnline ? "API en ligne" : "API hors ligne"}
      </div>
    </header>
  );
}