import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getJson } from "../api";
import { niceAxis } from "../utils/niceAxis";
import { shortLabel, wrapAxisLabel } from "../utils/shortLabel";

type PeriodMetric = {
  avg_net_pct: number;
  n: number;
  win_rate: number;
  thin: boolean;
  vs_random: number | null;
  vs_baseline?: number | null;
};

type RandomMetric = {
  available: boolean;
  avg_net_pct: number | null;
  n: number | null;
  win_rate: number | null;
  thin: boolean;
  vs_random: number | null;
};

type CompareItem = {
  pattern: string;
  version: number | null;
  metrics: {
    tuning: PeriodMetric;
    held_out: PeriodMetric;
    random_tuning: RandomMetric;
    random_held_out: RandomMetric;
    baseline?: RandomMetric;
  } | null;
  report: {
    tuning?: { n: number; avg_net_pct: number; win_rate: number };
    held_out?: { n: number; avg_net_pct: number; win_rate: number };
    random_tuning?: { n: number; avg_net_pct: number; win_rate: number } | null;
    random_held_out?: { n: number; avg_net_pct: number; win_rate: number } | null;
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
  randomStroke: "#b8c4bc",
  randomFill: "rgba(184, 196, 188, 0.14)",
};

const RANDOM_HELP =
  "Random = average of 500 buys at random times, held 12 bars, same fees";

function solidOrHatch(series: "tuning" | "held_out", thin: boolean): string {
  return thin ? `url(#hatch-${series})` : COLOR[series];
}

function formatVsRandom(vs: number | null | undefined): string {
  if (vs == null || Number.isNaN(vs)) return "n/a";
  return `${vs >= 0 ? "+" : ""}${vs.toFixed(2)}%`;
}

function AxisTick(props: {
  x?: number;
  y?: number;
  payload?: { value: string };
}) {
  const { x = 0, y = 0, payload } = props;
  const lines = wrapAxisLabel(payload?.value ?? "", 11);
  return (
    <g transform={`translate(${x},${y})`}>
      {lines.map((line, i) => (
        <text
          key={i}
          x={0}
          y={0}
          dy={14 + i * 13}
          textAnchor="middle"
          fill="#8fa396"
          fontSize={11}
        >
          {line}
        </text>
      ))}
    </g>
  );
}

/** Only label striped (thin) bars — full n lives in the tooltip for every series. */
function ThinOnlyNLabel(props: {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  value?: number | null;
  payload?: Record<string, unknown>;
  thinKey: string;
}) {
  const { x = 0, y = 0, width = 0, height = 0, value, payload, thinKey } = props;
  if (!payload?.[thinKey] || value == null) return null;
  const tip = height >= 0 ? y - 3 : y + height - 3;
  return (
    <text
      x={x + width / 2}
      y={tip}
      textAnchor="middle"
      fill="#c5d0c8"
      fontSize={9}
      fontFamily="var(--mono, ui-monospace, monospace)"
    >
      {`n=${value}`}
    </text>
  );
}

type LegendPayload = { value?: string; color?: string; dataKey?: string | number };

function CompareLegend(props: {
  payload?: LegendPayload[];
  minN: number;
}) {
  const { payload = [], minN } = props;
  return (
    <ul className="compare-legend">
      {payload.map((entry) => {
        const key = String(entry.dataKey ?? entry.value);
        const isRandom = key.startsWith("random_");
        return (
          <li key={key} className="compare-legend-item">
            <span
              className={
                isRandom ? "compare-legend-swatch outline" : "compare-legend-swatch"
              }
              style={
                isRandom
                  ? { borderColor: COLOR.randomStroke }
                  : { background: entry.color }
              }
            />
            <span>{entry.value}</span>
          </li>
        );
      })}
      <li className="compare-legend-item">
        <span className="compare-legend-swatch hatch" />
        <span>{`Striped = fewer than ${minN} trades (unreliable)`}</span>
      </li>
    </ul>
  );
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
        setSelected(keys);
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
          const rt = m.random_tuning;
          const rh = m.random_held_out;
          return {
            pattern: item.pattern,
            label: shortLabel(item.pattern, names[item.pattern]),
            fullName: names[item.pattern] || item.pattern,
            tuning: m.tuning.avg_net_pct,
            random_tuning: rt.available ? rt.avg_net_pct : null,
            held_out: m.held_out.avg_net_pct,
            random_held_out: rh.available ? rh.avg_net_pct : null,
            tuning_n: m.tuning.n,
            random_tuning_n: rt.n,
            held_out_n: m.held_out.n,
            random_held_out_n: rh.n,
            tuning_thin: m.tuning.thin,
            random_tuning_thin: rt.thin,
            held_out_thin: m.held_out.thin,
            random_held_out_thin: rh.thin,
            random_tuning_available: rt.available,
            random_held_out_available: rh.available,
            tuning_vs_random: m.tuning.vs_random,
            held_out_vs_random: m.held_out.vs_random,
          };
        }),
    [data, names]
  );

  const yAxis = useMemo(() => {
    const vals = chartData.flatMap((d) =>
      [d.tuning, d.held_out, d.random_tuning, d.random_held_out].filter(
        (v): v is number => typeof v === "number" && !Number.isNaN(v)
      )
    );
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
        Side-by-side patterns with sample counts and per-period Random. Striped bars mean n &lt;{" "}
        {minN} (unreliable) and show n= on the bar; hover any bar for full counts. Outlined bars
        are Random for that period. Prefer the vs Random delta in a down market.
      </p>
      <p className="note compare-help" title={RANDOM_HELP}>
        {RANDOM_HELP}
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
              <span>{shortLabel(key, names[key])}</span>
            </label>
          ))}
        </div>
      </div>

      <div style={{ width: "100%", height: 460 }}>
        <ResponsiveContainer>
          <BarChart
            data={chartData}
            margin={{ top: 12, right: 16, left: 52, bottom: 56 }}
            barCategoryGap="18%"
          >
            <defs>
              {(["tuning", "held_out"] as const).map((series) => (
                <pattern
                  key={series}
                  id={`hatch-${series}`}
                  patternUnits="userSpaceOnUse"
                  width={7}
                  height={7}
                  patternTransform="rotate(35)"
                >
                  <rect width={7} height={7} fill={COLOR[series]} fillOpacity={0.28} />
                  <line
                    x1={0}
                    y1={0}
                    x2={0}
                    y2={7}
                    stroke={COLOR[series]}
                    strokeWidth={2.2}
                    strokeOpacity={0.9}
                  />
                </pattern>
              ))}
              <pattern
                id="hatch-random"
                patternUnits="userSpaceOnUse"
                width={7}
                height={7}
                patternTransform="rotate(35)"
              >
                <rect width={7} height={7} fill={COLOR.randomFill} />
                <line
                  x1={0}
                  y1={0}
                  x2={0}
                  y2={7}
                  stroke={COLOR.randomStroke}
                  strokeWidth={2}
                  strokeOpacity={0.85}
                />
              </pattern>
            </defs>
            <CartesianGrid stroke="rgba(231,239,232,0.12)" />
            <XAxis
              dataKey="label"
              stroke="#8fa396"
              interval={0}
              height={52}
              tick={<AxisTick />}
              tickMargin={4}
            />
            <YAxis
              stroke="#8fa396"
              domain={yAxis.domain}
              ticks={yAxis.ticks}
              tickFormatter={(v) => `${Number(v)}`}
              width={48}
            />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const row = payload[0]?.payload as (typeof chartData)[number] | undefined;
                if (!row) return null;
                return (
                  <div className="compare-tooltip">
                    <div>
                      <strong>{row.fullName}</strong>
                    </div>
                    <div>
                      Tuning {row.tuning.toFixed(2)}% · n={row.tuning_n}
                      {row.tuning_thin ? " (thin)" : ""} · vs Random{" "}
                      {formatVsRandom(row.tuning_vs_random)}
                    </div>
                    <div>
                      Random (tuning){" "}
                      {row.random_tuning_available && row.random_tuning != null
                        ? `${row.random_tuning.toFixed(2)}% · n=${row.random_tuning_n}`
                        : "n/a"}
                    </div>
                    <div>
                      Held-out {row.held_out.toFixed(2)}% · n={row.held_out_n}
                      {row.held_out_thin ? " (thin)" : ""} · vs Random{" "}
                      {formatVsRandom(row.held_out_vs_random)}
                    </div>
                    <div>
                      Random (held-out){" "}
                      {row.random_held_out_available && row.random_held_out != null
                        ? `${row.random_held_out.toFixed(2)}% · n=${row.random_held_out_n}`
                        : "n/a"}
                    </div>
                    <div className="compare-tooltip-help">{RANDOM_HELP}</div>
                  </div>
                );
              }}
            />
            <Legend
              verticalAlign="top"
              align="left"
              height={48}
              content={<CompareLegend minN={minN} />}
            />
            <Bar dataKey="tuning" name="Tuning avg %" fill={COLOR.tuning} maxBarSize={28}>
              {chartData.map((d) => (
                <Cell key={`t-${d.pattern}`} fill={solidOrHatch("tuning", d.tuning_thin)} />
              ))}
              <LabelList
                dataKey="tuning_n"
                content={<ThinOnlyNLabel thinKey="tuning_thin" />}
              />
            </Bar>
            <Bar
              dataKey="random_tuning"
              name="Random buys %"
              fill={COLOR.randomFill}
              stroke={COLOR.randomStroke}
              strokeWidth={1.5}
              strokeDasharray="4 3"
              maxBarSize={28}
            >
              {chartData.map((d) => (
                <Cell
                  key={`rt-${d.pattern}`}
                  fill={
                    !d.random_tuning_available
                      ? "transparent"
                      : d.random_tuning_thin
                        ? "url(#hatch-random)"
                        : COLOR.randomFill
                  }
                  stroke={d.random_tuning_available ? COLOR.randomStroke : "transparent"}
                  strokeWidth={1.5}
                  strokeDasharray="4 3"
                />
              ))}
              <LabelList
                dataKey="random_tuning_n"
                content={<ThinOnlyNLabel thinKey="random_tuning_thin" />}
              />
            </Bar>
            <Bar dataKey="held_out" name="Held-out avg %" fill={COLOR.held_out} maxBarSize={28}>
              {chartData.map((d) => (
                <Cell key={`h-${d.pattern}`} fill={solidOrHatch("held_out", d.held_out_thin)} />
              ))}
              <LabelList
                dataKey="held_out_n"
                content={<ThinOnlyNLabel thinKey="held_out_thin" />}
              />
            </Bar>
            <Bar
              dataKey="random_held_out"
              name="Random buys % (held-out)"
              fill={COLOR.randomFill}
              stroke={COLOR.randomStroke}
              strokeWidth={1.5}
              strokeDasharray="4 3"
              maxBarSize={28}
            >
              {chartData.map((d) => (
                <Cell
                  key={`rh-${d.pattern}`}
                  fill={
                    !d.random_held_out_available
                      ? "transparent"
                      : d.random_held_out_thin
                        ? "url(#hatch-random)"
                        : COLOR.randomFill
                  }
                  stroke={d.random_held_out_available ? COLOR.randomStroke : "transparent"}
                  strokeWidth={1.5}
                  strokeDasharray="4 3"
                />
              ))}
              <LabelList
                dataKey="random_held_out_n"
                content={<ThinOnlyNLabel thinKey="random_held_out_thin" />}
              />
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
                {row.tuning_thin ? " (thin)" : ""} · avg {row.tuning.toFixed(2)}% · vs Random{" "}
                <strong>{formatVsRandom(row.tuning_vs_random)}</strong>
              </span>
              <span className={row.random_tuning_thin ? "thin" : undefined}>
                Random (tuning){" "}
                {row.random_tuning_available && row.random_tuning != null ? (
                  <>
                    n <strong>{row.random_tuning_n}</strong>
                    {row.random_tuning_thin ? " (thin)" : ""} · avg {row.random_tuning.toFixed(2)}%
                  </>
                ) : (
                  <strong>n/a</strong>
                )}
              </span>
              <span className={row.held_out_thin ? "thin" : undefined}>
                Held-out n <strong>{row.held_out_n}</strong>
                {row.held_out_thin ? " (thin)" : ""} · avg {row.held_out.toFixed(2)}% · vs Random{" "}
                <strong>{formatVsRandom(row.held_out_vs_random)}</strong>
              </span>
              <span className={row.random_held_out_thin ? "thin" : undefined}>
                Random (held-out){" "}
                {row.random_held_out_available && row.random_held_out != null ? (
                  <>
                    n <strong>{row.random_held_out_n}</strong>
                    {row.random_held_out_thin ? " (thin)" : ""} · avg{" "}
                    {row.random_held_out.toFixed(2)}%
                  </>
                ) : (
                  <strong>n/a</strong>
                )}
              </span>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
