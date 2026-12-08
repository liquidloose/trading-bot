import { useEffect, useState } from "react";
import { getJson } from "../api";

type RandomStats = { n: number; avg_net_pct: number; win_rate: number };

type Report = {
  report: {
    tuning?: { n: number; avg_net_pct: number; win_rate: number };
    held_out?: { n: number; avg_net_pct: number; win_rate: number };
    random_tuning?: RandomStats | null;
    random_held_out?: RandomStats | null;
    /** Legacy keys — still read for older stored runs */
    random_baseline_tuning?: RandomStats | null;
    random_baseline_held_out?: RandomStats | null;
    slices?: Array<{
      dimension: string;
      value: string;
      n: number;
      avg_net_pct: number;
      win_rate: number;
      thin: boolean;
    }>;
    fomc_cpi_policies?: Record<string, unknown>;
    lookalike?: Record<string, unknown>;
    n_detections?: number;
    multiple_test_note?: string | null;
    exit_note?: string | null;
  } | null;
  pattern?: string;
};

const RANDOM_HELP =
  "Random = average of 500 buys at random times, held 12 bars, same fees";

function pickRandom(
  report: NonNullable<Report["report"]>,
  period: "tuning" | "held_out"
): RandomStats | null {
  const next = report[`random_${period}` as const];
  if (next) return next;
  const legacy = report[`random_baseline_${period}` as const];
  return legacy ?? null;
}

function formatAvg(stats: RandomStats | null): string {
  if (!stats) return "n/a";
  return `${stats.avg_net_pct.toFixed(2)}%`;
}

function formatN(stats: RandomStats | null): string {
  if (!stats) return "n/a";
  return String(stats.n);
}

function vsRandom(
  periodAvg: number | undefined,
  random: RandomStats | null
): string {
  if (periodAvg == null || !random) return "n/a";
  const delta = periodAvg - random.avg_net_pct;
  return `${delta >= 0 ? "+" : ""}${delta.toFixed(2)}%`;
}

export function ResultsView() {
  const [data, setData] = useState<Report | null>(null);

  useEffect(() => {
    getJson<Report>("/api/results?pattern=bull_pennant").then(setData).catch(console.error);
  }, []);

  const r = data?.report;
  const randomTuning = r ? pickRandom(r, "tuning") : null;
  const randomHeldOut = r ? pickRandom(r, "held_out") : null;

  return (
    <section className="panel">
      <h2>Results</h2>
      <p className="note">
        Average move, win rate after fees, sample count, Random, and tuning vs held-out. Thin
        slices are greyed out.
      </p>
      <p className="note compare-help" title={RANDOM_HELP}>
        {RANDOM_HELP}
      </p>
      {!r && (
        <p className="note">
          No backtest report yet. Run <code>python manage.py run_study</code>.
        </p>
      )}
      {r && (
        <>
          {r.multiple_test_note && <p className="note">{r.multiple_test_note}</p>}
          {r.exit_note && <p className="note">{r.exit_note}</p>}
          <div className="meta">
            <span>
              Detections <strong>{r.n_detections ?? "—"}</strong>
            </span>
            <span>
              Tuning avg <strong>{r.tuning?.avg_net_pct?.toFixed(2) ?? "—"}%</strong> (n=
              {r.tuning?.n ?? 0}) · vs Random{" "}
              <strong>{vsRandom(r.tuning?.avg_net_pct, randomTuning)}</strong>
            </span>
            <span>
              Tuning win <strong>{((r.tuning?.win_rate ?? 0) * 100).toFixed(1)}%</strong>
            </span>
            <span>
              Random (tuning) <strong>{formatAvg(randomTuning)}</strong> (n=
              {formatN(randomTuning)})
            </span>
            <span>
              Held-out avg <strong>{r.held_out?.avg_net_pct?.toFixed(2) ?? "—"}%</strong> (n=
              {r.held_out?.n ?? 0}) · vs Random{" "}
              <strong>{vsRandom(r.held_out?.avg_net_pct, randomHeldOut)}</strong>
            </span>
            <span>
              Random (held-out) <strong>{formatAvg(randomHeldOut)}</strong> (n=
              {formatN(randomHeldOut)})
            </span>
          </div>
          <h3>Context slices</h3>
          <table className="table">
            <thead>
              <tr>
                <th>Dimension</th>
                <th>Value</th>
                <th>n</th>
                <th>Avg net %</th>
                <th>Win rate</th>
              </tr>
            </thead>
            <tbody>
              {(r.slices ?? []).map((s) => (
                <tr key={`${s.dimension}-${s.value}`} className={s.thin ? "thin" : undefined}>
                  <td>{s.dimension}</td>
                  <td>{s.value}</td>
                  <td>{s.n}</td>
                  <td>{s.avg_net_pct.toFixed(2)}</td>
                  <td>{(s.win_rate * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
          <h3>FOMC/CPI policies (side by side)</h3>
          <pre style={{ whiteSpace: "pre-wrap", fontFamily: "var(--mono)", fontSize: "0.85rem" }}>
            {JSON.stringify(r.fomc_cpi_policies, null, 2)}
          </pre>
          <h3>Look-alike filter</h3>
          <pre style={{ whiteSpace: "pre-wrap", fontFamily: "var(--mono)", fontSize: "0.85rem" }}>
            {JSON.stringify(r.lookalike, null, 2)}
          </pre>
        </>
      )}
    </section>
  );
}
