import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { PricePoint } from "../api/client";
import { formatPrice } from "../format";

const shortDate = (time: number) =>
  new Date(time).toLocaleString("fr-FR", { day: "2-digit", month: "2-digit", hour: "2-digit" });

export default function PriceChart({ points }: { points: PricePoint[] }) {
  if (points.length === 0) {
    return <p className="empty">Pas encore d'historique pour ce carburant.</p>;
  }

  const data = [...points, { ...points[points.length - 1], updated_at: new Date().toISOString() }]
    .map((point) => ({ time: new Date(point.updated_at).getTime(), price: point.price }));

  return (
    <ResponsiveContainer width="100%" height={190}>
      <AreaChart data={data} margin={{ top: 10, right: 6, bottom: 0, left: 0 }}>
        <defs>
          <linearGradient id="priceFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#00f5a0" stopOpacity={0.35} />
            <stop offset="100%" stopColor="#00f5a0" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid stroke="#1a232d" vertical={false} />
        <XAxis
          dataKey="time"
          type="number"
          scale="time"
          domain={["dataMin", "dataMax"]}
          tickFormatter={shortDate}
          stroke="#4b5866"
          fontSize={11}
          tickLine={false}
          axisLine={false}
          minTickGap={28}
        />
        <YAxis
          domain={["dataMin - 0.02", "dataMax + 0.02"]}
          tickFormatter={(value: number) => value.toFixed(2)}
          stroke="#4b5866"
          fontSize={11}
          tickLine={false}
          axisLine={false}
          width={38}
        />
        <Tooltip
          contentStyle={{ background: "#0d141b", border: "1px solid #223040", borderRadius: 10 }}
          labelStyle={{ color: "#7d8b99" }}
          labelFormatter={(time) => new Date(Number(time)).toLocaleString("fr-FR")}
          formatter={(value) => [formatPrice(Number(value)), "Prix"]}
        />
        {/* stepAfter : le prix reste constant jusqu'au changement suivant */}
        <Area
          type="stepAfter"
          dataKey="price"
          stroke="#00f5a0"
          strokeWidth={2}
          fill="url(#priceFill)"
          isAnimationActive={false}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}