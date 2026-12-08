import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getJson } from "../api";
import { niceAxis } from "../utils/niceAxis";

type PeriodMetric = {
  avg_net_pct: number;
  n: number;
  win_rate: number;
  thin: boolean;
  vs_baseline: number | null;
};

type CompareItem = {
  pattern: string;
  version: number | null;
  metrics: {
    tuning: PeriodMetric;
    held_out: PeriodMetric;
    baseline: PeriodMetric;
  } | null;
  report: {
    tuning?: { n: number; avg_net_pct: number; win_rate: number };
    held_out?: { n: number; avg_net_pct: number; win_rate: number };
    random_baseline_tuning?: { n: number; avg_net_pct: number; win_rate: number };
  } | null;
};

type CompareResponse = {
  items: CompareItem[];
  available: string[];
  min_slice_samples: number;
};

type PatternRow = { key: string; version: number; name: string };

const COLOR = {
  tuning: "#c4a35a",
  held_out: "#3d8f6e",
  baseline: "#5a6b60",
  thin: "#4a554e",
};

function fillFor(series: "tuning" | "held_out" | "baseline", thin: boolean) {
  return thin ? COLOR.thin : COLOR[series];
}

export function CompareView() {
  const [available, setAvailable] = useState<string[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [data, setData] = useState<CompareResponse | null>(null);
  const [names, setNames] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getJson<PatternRow[]>("/api/patterns")
      .then((rows) => {
        const keys = [...new Set(rows.map((r) => r.key))];
        const label: Record<string, string> = {};
        rows.forEach((r) => {
          label[r.key] = r.name || r.key;
        });
        setNames(label);
        setAvailable(keys);
        setSelected(keys); // default: all
      })
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, []);

  useEffect(() => {
    if (!selected.length) {
      setData({ items: [], available, min_slice_samples: 20 });
      return;
    }
    const q = encodeURIComponent(selected.join(","));
    getJson<CompareResponse>(`/api/compare?patterns=${q}`)
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [selected, available]);

  const chartData = useMemo(
    () =>
      (data?.items ?? [])
        .filter((item) => item.metrics)
        .map((item) => {
          const m = item.metrics!;
          return {
            pattern: item.pattern,
            label: names[item.pattern] || item.pattern,
            tuning: m.tuning.avg_net_pct,
            held_out: m.held_out.avg_net_pct,
            baseline: m.baseline.avg_net_pct,
            tuning_n: m.tuning.n,
            held_out_n: m.held_out.n,
            baseline_n: m.baseline.n,
            tuning_thin: m.tuning.thin,
            held_out_thin: m.held_out.thin,
            baseline_thin: m.baseline.thin,
            tuning_vs_baseline: m.tuning.vs_baseline ?? 0,
            held_out_vs_baseline: m.held_out.vs_baseline ?? 0,
          };
        }),
    [data, names]
  );

  const yAxis = useMemo(() => {
    const vals = chartData.flatMap((d) => [d.tuning, d.held_out, d.baseline]);
    if (!vals.length) return niceAxis(-1, 1);
    return niceAxis(Math.min(...vals), Math.max(...vals));
  }, [chartData]);

  const minN = data?.min_slice_samples ?? 20;

  function toggle(key: string) {
    setSelected((prev) =>
      prev.includes(key) ? prev.filter((k) => k !== key) : [...prev, key]
    );
  }

  function selectAll() {
    setSelected(available);
  }

  function selectNone() {
    setSelected([]);
  }

  return (
    <section className="panel">
      <h2>Compare</h2>
      <p className="note">
        Side-by-side patterns with sample counts and baselines. Bars with n &lt; {minN} are greyed
        (thin). Each period is judged on its own n. Prefer the vs-baseline delta in a down market.
      </p>
      {error && <p className="note">{error}</p>}

      <div className="compare-picker">
        <div className="compare-picker-actions">
          <button type="button" onClick={selectAll}>
            All
          </button>
          <button type="button" onClick={selectNone}>
            None
          </button>
        </div>
        <div className="compare-picker-list">
          {available.map((key) => (
            <label key={key} className="compare-picker-item">
              <input
                type="checkbox"
                checked={selected.includes(key)}
                onChange={() => toggle(key)}
              />
              <span>{names[key] || key}</span>
            </label>
          ))}
        </div>
      </div>

      <div style={{ width: "100%", height: 400 }}>
        <ResponsiveContainer>
          <BarChart
            data={chartData}
            margin={{ top: 8, right: 20, left: 36, bottom: 100 }}
          >
            <CartesianGrid stroke="rgba(231,239,232,0.12)" />
            <XAxis
              dataKey="pattern"
              stroke="#8fa396"
              interval={0}
              angle={-28}
              textAnchor="end"
              height={90}
              dy={10}
              tickMargin={8}
            />
            <YAxis
              stroke="#8fa396"
              domain={yAxis.domain}
              ticks={yAxis.ticks}
              tickFormatter={(v) => `${Number(v)}`}
              width={48}
            />
            <Tooltip
              content={({ active, payload, label }) => {
                if (!active || !payload?.length) return null;
                const row = chartData.find((d) => d.pattern === label);
                if (!row) return null;
                return (
                  <div className="compare-tooltip">
                    <div>
                      <strong>{row.label}</strong>
                    </div>
                    <div>
                      Tuning {row.tuning.toFixed(2)}% (n={row.tuning_n}
                      {row.tuning_thin ? ", thin" : ""}) · vs baseline{" "}
                      {row.tuning_vs_baseline >= 0 ? "+" : ""}
                      {row.tuning_vs_baseline.toFixed(2)}%
                    </div>
                    <div>
                      Held-out {row.held_out.toFixed(2)}% (n={row.held_out_n}
                      {row.held_out_thin ? ", thin" : ""}) · vs baseline{" "}
                      {row.held_out_vs_baseline >= 0 ? "+" : ""}
                      {row.held_out_vs_baseline.toFixed(2)}%
                    </div>
                    <div>
                      Random baseline {row.baseline.toFixed(2)}% (n={row.baseline_n}
                      {row.baseline_thin ? ", thin" : ""})
                    </div>
                  </div>
                );
              }}
            />
            <Legend
              verticalAlign="top"
              align="left"
              height={40}
              wrapperStyle={{ paddingBottom: 8, color: "#e7efe8" }}
              iconType="square"
            />
            {/* fill on Bar drives legend color; Cell overrides per-bar thin greying */}
            <Bar dataKey="tuning" name="Tuning avg %" fill={COLOR.tuning}>
              {chartData.map((d) => (
                <Cell key={`t-${d.pattern}`} fill={fillFor("tuning", d.tuning_thin)} />
              ))}
            </Bar>
            <Bar dataKey="held_out" name="Held-out avg %" fill={COLOR.held_out}>
              {chartData.map((d) => (
                <Cell key={`h-${d.pattern}`} fill={fillFor("held_out", d.held_out_thin)} />
              ))}
            </Bar>
            <Bar dataKey="baseline" name="Random baseline %" fill={COLOR.baseline}>
              {chartData.map((d) => (
                <Cell key={`b-${d.pattern}`} fill={fillFor("baseline", d.baseline_thin)} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="compare-grid">
        {chartData.map((row) => (
          <div key={row.pattern} className="compare-col">
            <h3>{row.label}</h3>
            <div className="meta">
              <span className={row.tuning_thin ? "thin" : undefined}>
                Tuning n <strong>{row.tuning_n}</strong>
                {row.tuning_thin ? " (thin)" : ""} · avg {row.tuning.toFixed(2)}% · vs base{" "}
                <strong>
                  {row.tuning_vs_baseline >= 0 ? "+" : ""}
                  {row.tuning_vs_baseline.toFixed(2)}%
                </strong>
              </span>
              <span className={row.held_out_thin ? "thin" : undefined}>
                Held-out n <strong>{row.held_out_n}</strong>
                {row.held_out_thin ? " (thin)" : ""} · avg {row.held_out.toFixed(2)}% · vs base{" "}
                <strong>
                  {row.held_out_vs_baseline >= 0 ? "+" : ""}
                  {row.held_out_vs_baseline.toFixed(2)}%
                </strong>
              </span>
              <span className={row.baseline_thin ? "thin" : undefined}>
                Baseline n <strong>{row.baseline_n}</strong>
                {row.baseline_thin ? " (thin)" : ""} · avg {row.baseline.toFixed(2)}%
              </span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
