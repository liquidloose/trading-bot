import { useEffect, useMemo, useState } from "react";
import { getJson } from "../api";

type HeatResponse = {
  pattern: string;
  cells: Record<string, { n: number; avg_net_pct: number; thin: boolean }>;
};

export function HeatmapView() {
  const [data, setData] = useState<HeatResponse | null>(null);

  useEffect(() => {
    getJson<HeatResponse>("/api/heatmap?pattern=bull_pennant").then(setData).catch(console.error);
  }, []);

  const { poles, pens, grid } = useMemo(() => {
    const cells = data?.cells ?? {};
    const poles = new Set<number>();
    const pens = new Set<number>();
    Object.keys(cells).forEach((k) => {
      const [pr, pl] = k.split(":").map(Number);
      poles.add(pr);
      pens.add(pl);
    });
    return {
      poles: [...poles].sort((a, b) => a - b),
      pens: [...pens].sort((a, b) => a - b),
      grid: cells,
    };
  }, [data]);

  return (
    <section className="panel">
      <h2>Shape heatmap</h2>
      <p className="note">
        Pole steepness (rows, % rise bucket) vs pennant length (columns, bars). Thin cells greyed.
      </p>
      {!Object.keys(grid).length && <p className="note">No shape cells yet.</p>}
      {!!Object.keys(grid).length && (
        <table className="table">
          <thead>
            <tr>
              <th>pole\\pennant</th>
              {pens.map((p) => (
                <th key={p}>{p}+</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {poles.map((pr) => (
              <tr key={pr}>
                <td>{pr}%+</td>
                {pens.map((pl) => {
                  const cell = grid[`${pr}:${pl}`];
                  if (!cell) return <td key={pl}>—</td>;
                  return (
                    <td key={pl} className={cell.thin ? "thin" : undefined}>
                      {cell.avg_net_pct.toFixed(1)}% (n={cell.n})
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
