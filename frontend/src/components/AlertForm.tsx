import { useEffect, useState, type FormEvent } from "react";

import { api, type AlertCreated, type Fuel } from "../api/client";
import { formatDistance } from "../format";

interface Props {
  center: { lat: number; lon: number; label: string };
  fuel: Fuel;
  radiusM: number;
  suggestedThreshold: number | null;
  onClose: () => void;
}

export default function AlertForm({ center, fuel, radiusM, suggestedThreshold, onClose }: Props) {
  const [threshold, setThreshold] = useState(suggestedThreshold?.toFixed(3) ?? "");
  const [channel, setChannel] = useState<"telegram" | "email">("telegram");
  const [target, setTarget] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<AlertCreated | null>(null);

  // Échap ferme la fenêtre
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const alert = await api.createAlert({
        fuel,
        threshold: Number(threshold),
        latitude: center.lat,
        longitude: center.lon,
        radius_m: radiusM,
        channel,
        target: target.trim(),
      });
      setCreated(alert);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erreur inconnue");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="overlay" onClick={onClose}>
      {/* stopPropagation : un clic DANS la fenêtre ne doit pas la fermer */}
      <div className="modal" onClick={(event) => event.stopPropagation()} role="dialog">
        <div className="modal__head">
          <h2>Nouvelle alerte</h2>
          <button className="btn btn--icon" onClick={onClose} aria-label="Fermer">
            ✕
          </button>
        </div>

        {created ? (
          <div className="success">
            <p>
              Alerte <strong>n°{created.id}</strong> créée. Vous serez prévenu dès que le{" "}
              {fuel} passe sous {threshold.replace(".", ",")} €.
            </p>
            <span className="label">Jeton de gestion à conserver</span>
            <code className="token">{created.manage_token}</code>
            <p className="muted small">
              Il ne sera plus jamais affiché. C'est le seul moyen de modifier ou supprimer
              cette alerte.
            </p>
            <div className="modal__actions">
              <button
                className="btn"
                onClick={() => navigator.clipboard.writeText(created.manage_token)}
              >
                Copier le jeton
              </button>
              <button className="btn btn--primary" onClick={onClose}>
                Terminé
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="form">
            <p className="zone">
              <span className="label">Zone</span>
              {formatDistance(radiusM)} autour de <strong>{center.label}</strong> · {fuel}
            </p>

            <label className="field">
              <span className="label">Seuil (€/L)</span>
              <input
                type="number"
                step="0.001"
                min="0.5"
                max="4.999"
                required
                value={threshold}
                onChange={(event) => setThreshold(event.target.value)}
              />
            </label>

            <div className="field">
              <span className="label">Canal</span>
              <div className="segmented">
                {(["telegram", "email"] as const).map((option) => (
                  <button
                    key={option}
                    type="button"
                    className={channel === option ? "active" : ""}
                    onClick={() => setChannel(option)}
                  >
                    {option === "telegram" ? "Telegram" : "Email"}
                  </button>
                ))}
              </div>
            </div>

            <label className="field">
              <span className="label">{channel === "telegram" ? "Chat ID Telegram" : "Adresse email"}</span>
              <input
                type={channel === "email" ? "email" : "text"}
                inputMode={channel === "telegram" ? "numeric" : "email"}
                required
                value={target}
                onChange={(event) => setTarget(event.target.value)}
                placeholder={channel === "telegram" ? "123456789" : "vous@exemple.fr"}
              />
            </label>

            {error && <p className="form__error">{error}</p>}

            <div className="modal__actions">
              <button type="button" className="btn" onClick={onClose}>
                Annuler
              </button>
              <button type="submit" className="btn btn--primary" disabled={submitting}>
                {submitting ? "Création…" : "Créer l'alerte"}
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}