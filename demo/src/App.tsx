import { useEffect, useRef, useState } from "react";
import { fmt, getJSON, type Method, type Status } from "./api";
import { FridgeInput } from "./components/FridgeInput";
import { BoltIcon, FridgeIcon, ListIcon, Notice } from "./components/ui";
import { SearchView } from "./views/SearchView";

const TOP_CHOICES = [10, 20, 50, 100];

const TABS: { key: Method; label: string; hint: string; about: string; Icon: typeof BoltIcon }[] = [
  {
    key: "brute",
    label: "Standard search",
    hint: "Checks every recipe",
    about: "Standard search compares your ingredients with every recipe in the collection, one at a time (brute force).",
    Icon: ListIcon,
  },
  {
    key: "fast",
    label: "Fast search",
    hint: "Uses an ingredient index",
    about:
      "Fast search uses an ingredient index (an inverted index) to look only at recipes that contain your ingredients. It returns exactly the same recipes, much sooner.",
    Icon: BoltIcon,
  },
];

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [offline, setOffline] = useState(false);
  // The search lives in the address bar, so a search can be bookmarked or shared.
  const [tab, setTab] = useState<Method>(() => (new URLSearchParams(location.search).get("mode") === "standard" ? "brute" : "fast"));
  const [top, setTop] = useState<number>(() => {
    const n = Number(new URLSearchParams(location.search).get("top"));
    return TOP_CHOICES.includes(n) ? n : 10;
  });
  const [items, setItems] = useState<string[]>(() =>
    (new URLSearchParams(location.search).get("items") ?? "").split(",").map((s) => s.trim()).filter(Boolean),
  );
  const [examples, setExamples] = useState<string[][]>([]);
  const [times, setTimes] = useState<Record<string, number>>({}); // `${method}:${fridge}` -> ms
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  // Poll the API until the recipes are loaded.
  useEffect(() => {
    let stop = false;
    const tick = () =>
      getJSON<Status>("/api/status")
        .then((s) => {
          if (stop) return;
          setStatus(s);
          setOffline(false);
          if (!s.ready && !s.error) setTimeout(tick, 1000);
        })
        .catch(() => {
          if (stop) return;
          setOffline(true);
          setTimeout(tick, 2000);
        });
    tick();
    return () => {
      stop = true;
    };
  }, []);

  useEffect(() => {
    const q = new URLSearchParams();
    if (items.length) q.set("items", items.join(","));
    if (tab === "brute") q.set("mode", "standard");
    if (top !== 10) q.set("top", String(top));
    const qs = q.toString().replaceAll("%2C", ",");
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
  }, [items, tab, top]);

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
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-line bg-white print:hidden">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-4">
          <a href="/" className="flex items-center gap-2.5 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-leaf">
            <span className="grid size-9 place-items-center rounded-xl bg-leaf text-white">
              <FridgeIcon width={20} height={20} />
            </span>
            <span className="text-lg font-bold text-ink">What’s in My Fridge?</span>
          </a>
          {ready && (
            <span className="hidden text-sm text-muted sm:block">
              {fmt(status!.recipes ?? 0)} {status!.min_rating ? `recipes rated ${status!.min_rating}★ and up` : "recipes"}
            </span>
          )}
        </div>
      </header>

      <main className="flex-1">
        <section className="border-b border-line bg-leaf-tint/60 print:hidden">
          <div className="mx-auto max-w-6xl px-5 pt-10 pb-8">
            <h1 className="max-w-2xl text-3xl font-bold tracking-tight text-ink sm:text-4xl">Cook with what you already have.</h1>
            <p className="mt-2 max-w-2xl text-lg text-muted">
              Tell us what’s in your fridge and we’ll find the recipes that use the most of it.
            </p>

            {offline && (
              <div className="mt-6">
                <Notice tone="error">
                  We can’t reach the recipe service. Start it from the project folder with: python -m uvicorn api.server:app --port 8000
                </Notice>
              </div>
            )}
            {status?.error && (
              <div className="mt-6">
                <Notice tone="error">The recipes failed to load: {status.error}</Notice>
              </div>
            )}
            {!offline && status && !ready && !status.error && <Loading stage={status.stage} />}

            {ready && !status!.ratings_loaded && (
              <div className="mt-6">
                <Notice tone="warn">
                  Star ratings aren’t loaded, so recipes of every rating are included.{" "}
                  {status!.ratings_note ?? "Restart the API to download them from Kaggle."}
                </Notice>
              </div>
            )}

            {ready && (
              <div className="mt-6 space-y-3">
                <FridgeInput items={items} onChange={setItems} max={status!.max_fridge} />
                {examples.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 text-sm">
                    <span className="text-muted">Try:</span>
                    {examples.map((ex) => (
                      <button
                        key={ex.join()}
                        type="button"
                        onClick={() => setItems(ex)}
                        className="rounded-full border border-line bg-white px-3 py-1 text-ink hover:border-leaf focus-visible:outline-2 focus-visible:outline-leaf"
                      >
                        {ex.join(", ")}
                      </button>
                    ))}
                    {items.length > 0 && (
                      <button
                        type="button"
                        onClick={() => setItems([])}
                        className="rounded px-2 py-1 text-muted underline-offset-2 hover:underline focus-visible:outline-2 focus-visible:outline-leaf"
                      >
                        Clear all
                      </button>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </section>

        {ready && (
          <div className="mx-auto max-w-6xl px-5 py-6">
            <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
              <div role="tablist" aria-label="Search method" className="inline-flex rounded-xl border border-line bg-white p-1 shadow-sm">
                {TABS.map((t, i) => (
                  <button
                    key={t.key}
                    ref={(el) => {
                      tabRefs.current[i] = el;
                    }}
                    role="tab"
                    id={`tab-${t.key}`}
                    aria-selected={tab === t.key}
                    aria-controls="search-panel"
                    tabIndex={tab === t.key ? 0 : -1}
                    onClick={() => setTab(t.key)}
                    onKeyDown={(e) => onTabKey(e, i)}
                    className={`flex items-center gap-2.5 rounded-lg px-4 py-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-leaf ${
                      tab === t.key ? "bg-leaf text-white" : "text-ink hover:bg-leaf-tint"
                    }`}
                  >
                    <t.Icon width={18} height={18} />
                    <span>
                      <span className="block text-sm font-semibold">{t.label}</span>
                      <span className={`block text-xs ${tab === t.key ? "text-white/80" : "text-muted"}`}>{t.hint}</span>
                    </span>
                  </button>
                ))}
              </div>
              <TopPicker value={top} onChange={setTop} />
            </div>
            <p className="mt-3 max-w-3xl text-sm text-muted print:hidden">{current.about}</p>

            <section role="tabpanel" id="search-panel" aria-labelledby={`tab-${tab}`} className="mt-5">
              <SearchView
                key={tab}
                items={items}
                method={tab}
                top={top}
                timeFor={(m, fridge) => times[`${m}:${fridge}`] ?? null}
                onTimed={(m, fridge, ms) => setTimes((t) => ({ ...t, [`${m}:${fridge}`]: ms }))}
              />
            </section>
          </div>
        )}
      </main>

      <footer className="border-t border-line bg-white print:hidden">
        <div className="mx-auto max-w-6xl px-5 py-5 text-sm text-muted">Recipes and ratings from Food.com{status?.min_rating ? `, rated ${status.min_rating} stars or higher` : ""}. Results rank recipes by how many of your ingredients they use, then by fewest extra ingredients.</div>
      </footer>
    </div>
  );
}

/** "Show top 10 / 20 / 50 / 100": a radio group styled as a segmented control. */
function TopPicker({ value, onChange }: { value: number; onChange: (n: number) => void }) {
  return (
    <fieldset className="flex items-center gap-3">
      <legend className="sr-only">Number of recipes to show</legend>
      <span aria-hidden className="text-sm font-medium text-muted">
        Show top
      </span>
      <div className="inline-flex rounded-xl border border-line bg-white p-1 shadow-sm">
        {TOP_CHOICES.map((n) => (
          <label
            key={n}
            className={`cursor-pointer rounded-lg px-3.5 py-1.5 text-sm font-semibold tabular-nums transition-colors has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-leaf ${
              value === n ? "bg-leaf text-white" : "text-ink hover:bg-leaf-tint"
            }`}
          >
            <input type="radio" name="top" value={n} checked={value === n} onChange={() => onChange(n)} className="sr-only" />
            {n}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function Loading({ stage }: { stage: string }) {
  return (
    <div role="status" className="mt-6 flex items-center gap-4 rounded-2xl border border-line bg-white px-5 py-4">
      <span className="size-6 shrink-0 animate-spin rounded-full border-2 border-leaf-light border-t-leaf" aria-hidden />
      <div>
        <p className="font-semibold text-ink">Getting the kitchen ready…</p>
        <p className="text-sm text-muted">{stage}. The first start takes about a minute.</p>
      </div>
    </div>
  );
}
