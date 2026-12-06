import { useEffect, useRef, useState } from "react";
import { fmt, getJSON, type CoverMethod, type Method, type Status } from "./api";
import { FridgeInput } from "./components/FridgeInput";
import { BasketIcon, BoltIcon, FridgeIcon, ListIcon, Notice } from "./components/ui";
import { CoverView } from "./views/CoverView";
import { SearchView } from "./views/SearchView";

const TOP_CHOICES = [10, 20, 50, 100];

type Mode = Method | CoverMethod;
type Tab = { key: Mode; label: string; hint: string; about: string; Icon: typeof BoltIcon };
type Group = { key: "match" | "similar" | "cover"; label: string; tabs: Tab[] };

// Every search method in the project, grouped by the question it answers.
const GROUPS: Group[] = [
  {
    key: "match",
    label: "Use my ingredients",
    tabs: [
      {
        key: "brute",
        label: "Standard search",
        hint: "Checks every recipe",
        about: "Standard search compares your ingredients with every recipe in the collection, one at a time (brute force).",
        Icon: ListIcon,
      },
      {
        key: "index",
        label: "Indexed search",
        hint: "Looks up by ingredient",
        about:
          "Indexed search keeps, for every ingredient, the list of recipes that use it (an inverted index), and scores only the recipes on your ingredients’ lists. Same recipes as Standard search.",
        Icon: BoltIcon,
      },
      {
        key: "fast",
        label: "Fast search",
        hint: "Sorted index, stops early",
        about:
          "Fast search uses the same ingredient lists, sorted so the best recipes come first, and stops as soon as it has enough (a ranked index). Same recipes, much sooner.",
        Icon: BoltIcon,
      },
    ],
  },
  {
    key: "similar",
    label: "Closest matches",
    tabs: [
      {
        key: "jaccard",
        label: "Exact similarity",
        hint: "Compares every recipe",
        about:
          "Ranks recipes by Jaccard similarity: shared ingredients divided by all the ingredients in your fridge and the recipe together, so recipes that need little else come first. Checks every recipe.",
        Icon: ListIcon,
      },
      {
        key: "lsh",
        label: "Quick similarity",
        hint: "MinHash + LSH",
        about:
          "Summarizes every recipe as a short MinHash signature and groups similar signatures into buckets (locality-sensitive hashing), then scores only the recipes in your fridge’s buckets. Much faster, but it can miss some of the exact results.",
        Icon: BoltIcon,
      },
    ],
  },
  {
    key: "cover",
    label: "Use up my fridge",
    tabs: [
      {
        key: "greedy",
        label: "Greedy",
        hint: "Best recipe each round",
        about: "Picks the recipe that uses the most of your remaining ingredients, again and again, until everything is used (greedy set cover).",
        Icon: BoltIcon,
      },
      {
        key: "exact_cover",
        label: "Exact",
        hint: "Tries combinations",
        about: "Tries combinations of recipes to find the true fewest that use everything (exact set cover). Slow for big fridges.",
        Icon: BasketIcon,
      },
    ],
  },
];
const ALL_TABS = GROUPS.flatMap((g) => g.tabs);
const groupOf = (m: Mode) => GROUPS.find((g) => g.tabs.some((t) => t.key === m))!;
const isCover = (m: Mode): m is CoverMethod => groupOf(m).key === "cover";

function initialMode(): Mode {
  const m = new URLSearchParams(location.search).get("mode");
  if (m === "standard") return "brute"; // links made before the extra tabs
  return ALL_TABS.find((t) => t.key === m)?.key ?? "fast";
}

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [offline, setOffline] = useState(false);
  // The search lives in the address bar, so a search can be bookmarked or shared.
  const [tab, setTab] = useState<Mode>(initialMode);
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
          // Keep polling until the recipes load, then until Quick similarity has its buckets.
          if (!s.ready && !s.error) setTimeout(tick, 1000);
          else if (s.ready && s.lsh_available && !s.lsh_ready && !s.similar_stage?.startsWith("Failed")) setTimeout(tick, 3000);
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
    if (tab !== "fast") q.set("mode", tab);
    if (top !== 10) q.set("top", String(top));
    const qs = q.toString().replaceAll("%2C", ",");
    history.replaceState(null, "", qs ? `?${qs}` : location.pathname);
  }, [items, tab, top]);

  useEffect(() => {
    if (status?.ready) getJSON<string[][]>("/api/examples").then(setExamples).catch(() => {});
  }, [status?.ready]);

  const ready = status?.ready;
  const group = groupOf(tab);
  const TABS = group.tabs;
  const current = TABS.find((t) => t.key === tab)!;
  const coverAvailable = isCover(tab) && (status?.cover_methods ?? []).includes(tab);
  // Quick similarity needs Rohan's lsh.py and a minute to fill its buckets after the recipes load.
  const disabledWhy = (m: Mode): string | null => {
    if (m !== "lsh" || !status) return null;
    if (!status.lsh_available) return "Not in the project yet";
    if (!status.lsh_ready) return status.similar_stage?.startsWith("Failed") ? "Failed to build" : "Getting ready…";
    return null;
  };
  const usable = TABS.filter((t) => !disabledWhy(t.key));

  const onTabKey = (e: React.KeyboardEvent, key: Mode) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    const i = usable.findIndex((t) => t.key === key);
    const j = (i + step + usable.length) % usable.length;
    setTab(usable[j].key);
    tabRefs.current[TABS.indexOf(usable[j])]?.focus();
  };
  const chooseGroup = (g: Group) => {
    if (g.key === group.key) return;
    setTab((g.tabs.find((t) => t.key === "fast" || t.key === "greedy") ?? g.tabs[0]).key);
  };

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
            <nav aria-label="What to find" className="mb-4 flex flex-wrap gap-x-6 gap-y-2 border-b border-line print:hidden">
              {GROUPS.map((g) => (
                <button
                  key={g.key}
                  type="button"
                  aria-current={g.key === group.key ? "page" : undefined}
                  onClick={() => chooseGroup(g)}
                  className={`-mb-px border-b-2 px-1 pb-2.5 text-sm font-semibold transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-leaf ${
                    g.key === group.key ? "border-leaf text-leaf-dark" : "border-transparent text-muted hover:text-ink"
                  }`}
                >
                  {g.label}
                </button>
              ))}
            </nav>
            <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
              <div role="tablist" aria-label="Search method" className="inline-flex flex-wrap rounded-xl border border-line bg-white p-1 shadow-sm">
                {TABS.map((t, i) => {
                  const why = disabledWhy(t.key);
                  return (
                    <button
                      key={t.key}
                      ref={(el) => {
                        tabRefs.current[i] = el;
                      }}
                      role="tab"
                      id={`tab-${t.key}`}
                      aria-selected={tab === t.key}
                      aria-controls="search-panel"
                      aria-disabled={why ? true : undefined}
                      tabIndex={tab === t.key ? 0 : -1}
                      onClick={() => !why && setTab(t.key)}
                      onKeyDown={(e) => onTabKey(e, t.key)}
                      className={`flex items-center gap-2.5 rounded-lg px-4 py-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-leaf ${
                        tab === t.key ? "bg-leaf text-white" : why ? "cursor-not-allowed text-muted opacity-60" : "text-ink hover:bg-leaf-tint"
                      }`}
                    >
                      <t.Icon width={18} height={18} />
                      <span>
                        <span className="block text-sm font-semibold">{t.label}</span>
                        <span className={`block text-xs ${tab === t.key ? "text-white/80" : "text-muted"}`}>{why ?? t.hint}</span>
                      </span>
                    </button>
                  );
                })}
              </div>
              {!isCover(tab) && <TopPicker value={top} onChange={setTop} />}
            </div>
            <p className="mt-3 max-w-3xl text-sm text-muted print:hidden">{current.about}</p>

            <section role="tabpanel" id="search-panel" aria-labelledby={`tab-${tab}`} className="mt-5">
              {isCover(tab) ? (
                <CoverView key={tab} items={items} method={tab} available={coverAvailable} />
              ) : (
                <SearchView
                  key={tab}
                  items={items}
                  method={tab}
                  top={top}
                  timeFor={(m, fridge) => times[`${m}:${fridge}`] ?? null}
                  onTimed={(m, fridge, ms) => setTimes((t) => ({ ...t, [`${m}:${fridge}`]: ms }))}
                />
              )}
            </section>
          </div>
        )}
      </main>

      <footer className="border-t border-line bg-white print:hidden">
        <div className="mx-auto max-w-6xl px-5 py-5 text-sm text-muted">Recipes and ratings from Food.com{status?.min_rating ? `, rated ${status.min_rating} stars or higher` : ""}.{group.key === "match" ? " Results rank recipes by how many of your ingredients they use, then by fewest extra ingredients." : group.key === "similar" ? " Results rank recipes by Jaccard similarity to your fridge." : ""}</div>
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
