import { useEffect, useRef, useState } from "react";
import { fmt, getJSON, type Status } from "./api";
import { FridgeInput } from "./components/FridgeInput";
import { Notice, Spinner } from "./components/ui";
import { COVER_MAX, CoverView } from "./views/CoverView";
import { DataView } from "./views/DataView";
import { MatchView } from "./views/MatchView";
import { SimilarView } from "./views/SimilarView";

const TABS = [
  { key: "match", label: "Exact match", owner: "Joaquin", blurb: "Brute force vs inverted index vs combination index" },
  { key: "similar", label: "Similar recipes", owner: "Rohan", blurb: "Exact Jaccard vs MinHash + LSH" },
  { key: "cover", label: "Use up my fridge", owner: "Sarah", blurb: "Greedy vs exact set cover" },
  { key: "data", label: "The data", owner: "Henry", blurb: "What cleaning does to the recipes" },
] as const;
type TabKey = (typeof TABS)[number]["key"];

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [statusError, setStatusError] = useState<string | null>(null);
  const [tab, setTab] = useState<TabKey>("match");
  const [items, setItems] = useState<string[]>([]);
  const [examples, setExamples] = useState<string[][]>([]);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  // Poll the API until its indexes are built.
  useEffect(() => {
    let stop = false;
    const tick = () =>
      getJSON<Status>("/api/status")
        .then((s) => {
          if (stop) return;
          setStatus(s);
          setStatusError(null);
          if (!s.ready && !s.error) setTimeout(tick, 1000);
        })
        .catch(() => {
          if (stop) return;
          setStatusError("Can't reach the API on port 8000. Start it with: python -m uvicorn api.server:app --port 8000");
          setTimeout(tick, 2000);
        });
    tick();
    return () => {
      stop = true;
    };
  }, []);

  useEffect(() => {
    if (status?.ready) getJSON<string[][]>("/api/examples").then(setExamples).catch(() => {});
  }, [status?.ready]);

  const onTabKey = (e: React.KeyboardEvent, i: number) => {
    const next = e.key === "ArrowRight" ? i + 1 : e.key === "ArrowLeft" ? i - 1 : null;
    if (next === null) return;
    const j = (next + TABS.length) % TABS.length;
    setTab(TABS[j].key);
    tabRefs.current[j]?.focus();
  };

  const ready = status?.ready;
  const current = TABS.find((t) => t.key === tab)!;

  return (
    <div className="min-h-screen">
      <header className="bg-char text-white">
        <div className="mx-auto max-w-6xl px-5 pt-8 pb-6">
          <p className="text-xs font-bold tracking-[0.2em] text-leaf-light uppercase">CSCE 310 · Recipe matching demo</p>
          <div className="mt-2 flex flex-wrap items-end justify-between gap-3">
            <h1 className="text-3xl font-bold sm:text-4xl">What’s in My Fridge?</h1>
            {ready && <p className="text-sm text-white/70">{fmt(status!.recipes ?? 0)} Food.com recipes loaded</p>}
          </div>
          <nav className="mt-6 flex gap-1 overflow-x-auto" role="tablist" aria-label="Demo views">
            {TABS.map((t, i) => (
              <button
                key={t.key}
                ref={(el) => {
                  tabRefs.current[i] = el;
                }}
                role="tab"
                id={`tab-${t.key}`}
                aria-selected={tab === t.key}
                aria-controls={`panel-${t.key}`}
                tabIndex={tab === t.key ? 0 : -1}
                onClick={() => setTab(t.key)}
                onKeyDown={(e) => onTabKey(e, i)}
                className={`shrink-0 rounded-t-xl px-4 py-2.5 text-left focus-visible:outline-2 focus-visible:outline-leaf-light ${
                  tab === t.key ? "bg-[#fafafa] text-ink" : "text-white/80 hover:bg-white/10"
                }`}
              >
                <span className="block text-sm font-bold">{t.label}</span>
                <span className={`block text-xs ${tab === t.key ? "text-muted" : "text-white/60"}`}>{t.owner}</span>
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-6">
        {statusError && <Notice tone="error">{statusError}</Notice>}
        {status?.error && <Notice tone="error">The API failed to load the data: {status.error}</Notice>}
        {!statusError && status && !ready && !status.error && <Spinner label={`Preparing ${fmt(status.n)} recipes: ${status.stage}…`} />}

        {ready && (
          <>
            {tab !== "data" && (
              <div className="mb-6 space-y-3">
                <FridgeInput items={items} onChange={setItems} max={COVER_MAX} />
                {examples.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="text-muted">Try:</span>
                    {examples.map((ex) => (
                      <button
                        key={ex.join()}
                        type="button"
                        onClick={() => setItems(ex)}
                        className="rounded-full border border-line bg-white px-3 py-1 hover:border-leaf focus-visible:outline-2 focus-visible:outline-leaf"
                      >
                        {ex.join(", ")}
                      </button>
                    ))}
                    {items.length > 0 && (
                      <button type="button" onClick={() => setItems([])} className="px-2 py-1 text-muted underline-offset-2 hover:underline">
                        Clear
                      </button>
                    )}
                  </div>
                )}
              </div>
            )}
            <section role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
              <p className="mb-4 text-sm text-muted">
                <b className="text-ink">{current.label}</b> · {current.blurb} · built by {current.owner}
              </p>
              {tab === "match" && <MatchView items={items} />}
              {tab === "similar" && <SimilarView items={items} />}
              {tab === "cover" && <CoverView items={items} />}
              {tab === "data" && <DataView />}
            </section>
          </>
        )}
      </main>
    </div>
  );
}
