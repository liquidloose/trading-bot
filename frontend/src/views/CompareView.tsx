import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getJson } from "../api";

type CompareResponse = {
  items: Array<{
    pattern: string;
    report: {
      tuning?: { n: number; avg_net_pct: number; win_rate: number };
      held_out?: { n: number; avg_net_pct: number; win_rate: number };
      random_baseline_tuning?: { avg_net_pct: number };
      n_detections?: number;
    } | null;
  }>;
};

export function CompareView() {
  const [data, setData] = useState<CompareResponse | null>(null);

  useEffect(() => {
    getJson<CompareResponse>(
      "/api/compare?patterns=bull_pennant,golden_cross,macd_bullish_cross"
    )
      .then(setData)
      .catch(console.error);
  }, []);

  const chartData =
    data?.items.map((item) => ({
      pattern: item.pattern,
      tuning: item.report?.tuning?.avg_net_pct ?? 0,
      held_out: item.report?.held_out?.avg_net_pct ?? 0,
      random: item.report?.random_baseline_tuning?.avg_net_pct ?? 0,
      n: item.report?.tuning?.n ?? 0,
    })) ?? [];

  return (
    <section className="panel">
      <h2>Compare</h2>
      <p className="note">Side-by-side filters/patterns with sample counts and baselines.</p>
      <div style={{ width: "100%", height: 320 }}>
        <ResponsiveContainer>
          <BarChart data={chartData}>
            <CartesianGrid stroke="rgba(231,239,232,0.12)" />
            <XAxis dataKey="pattern" stroke="#8fa396" />
            <YAxis stroke="#8fa396" />
            <Tooltip />
            <Legend />
            <Bar dataKey="tuning" fill="#c4a35a" name="Tuning avg %" />
            <Bar dataKey="held_out" fill="#3d8f6e" name="Held-out avg %" />
            <Bar dataKey="random" fill="#5a6b60" name="Random baseline %" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="compare-grid">
        {data?.items.map((item) => (
          <div key={item.pattern}>
            <h3>{item.pattern}</h3>
            <div className="meta">
              <span>
                n <strong>{item.report?.tuning?.n ?? 0}</strong>
              </span>
              <span>
                win <strong>{((item.report?.tuning?.win_rate ?? 0) * 100).toFixed(1)}%</strong>
              </span>
              <span>
                period <strong>tuning / held-out</strong>
              </span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
