import { useEffect, useState } from "react";
import { getJson } from "../api";

type Report = {
  report: {
    tuning?: { n: number; avg_net_pct: number; win_rate: number };
    held_out?: { n: number; avg_net_pct: number; win_rate: number };
    random_baseline_tuning?: { n: number; avg_net_pct: number; win_rate: number };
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

export function ResultsView() {
  const [data, setData] = useState<Report | null>(null);

  useEffect(() => {
    getJson<Report>("/api/results?pattern=bull_pennant").then(setData).catch(console.error);
  }, []);

  const r = data?.report;
  return (
    <section className="panel">
      <h2>Results</h2>
      <p className="note">
        Average move, win rate after fees, sample count, random baseline, and tuning vs held-out.
        Thin slices are greyed out.
      </p>
      {!r && <p className="note">No backtest report yet. Run <code>python manage.py run_study</code>.</p>}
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
              {r.tuning?.n ?? 0})
            </span>
            <span>
              Tuning win <strong>{((r.tuning?.win_rate ?? 0) * 100).toFixed(1)}%</strong>
            </span>
            <span>
              Held-out avg <strong>{r.held_out?.avg_net_pct?.toFixed(2) ?? "—"}%</strong> (n=
              {r.held_out?.n ?? 0}) · label <strong>held-out</strong>
            </span>
            <span>
              Random baseline <strong>{r.random_baseline_tuning?.avg_net_pct?.toFixed(2) ?? "—"}%</strong>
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
