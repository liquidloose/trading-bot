import { useEffect, useMemo, useState } from "react";
import { getJson } from "./api";
import { DetectionsView } from "./views/DetectionsView";
import { ResultsView } from "./views/ResultsView";
import { CompareView } from "./views/CompareView";
import { HeatmapView } from "./views/HeatmapView";

type Tab = "detections" | "results" | "compare" | "heatmap";

export default function App() {
  const [tab, setTab] = useState<Tab>("detections");
  const tabs = useMemo(
    () =>
      [
        ["detections", "Detections"],
        ["results", "Results"],
        ["compare", "Compare"],
        ["heatmap", "Shape heatmap"],
      ] as const,
    []
  );

  useEffect(() => {
    document.title = "BTC Pattern Study";
  }, []);

  return (
    <div className="app">
      <h1 className="brand">BTC Pattern Study</h1>
      <p className="tagline">
        Phase 1A research dashboard — pennants and five indicator families (including
        Detzel-style price-above-MA lengths as separate tests) measured against a random
        baseline, with held-out confirmation. No live orders yet.
      </p>
      <nav className="tabs" aria-label="Views">
        {tabs.map(([id, label]) => (
          <button
            key={id}
            className={tab === id ? "active" : ""}
            onClick={() => setTab(id)}
            type="button"
          >
            {label}
          </button>
        ))}
      </nav>
      {tab === "detections" && <DetectionsView />}
      {tab === "results" && <ResultsView />}
      {tab === "compare" && <CompareView />}
      {tab === "heatmap" && <HeatmapView />}
    </div>
  );
}

// silence unused in case tree-shaking; getJson used by views
void getJson;
