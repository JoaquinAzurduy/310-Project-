import { useEffect, useRef, useState } from "react";
import { fmt, formatMs, useSearch, type Method, type RecipeSummary } from "../api";
import { RecipeDetail } from "../components/RecipeDetail";
import { BasketIcon, BoltIcon, ClockIcon, Notice, Rating, Spinner } from "../components/ui";

type Props = {
  items: string[];
  method: Method;
  /** How many results to show. */
  top: number;
  /** Time a method took for a (cleaned) fridge, if it has run. */
  timeFor: (method: Method, fridge: string) => number | null;
  onTimed: (method: Method, fridge: string, ms: number) => void;
};

export function SearchView({ items, method, top, timeFor, onTimed }: Props) {
  const { data, error, loading } = useSearch(items, method, top);
  const [selected, setSelected] = useState<number | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);

  // New results: open the best match.
  useEffect(() => {
    setSelected(data?.results[0]?.id ?? null);
    if (data && data.results.length) onTimed(data.method, `${top}:${data.fridge.join("|")}`, data.ms);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data]);

  if (!items.length) return <EmptyState />;
  if (error) return <Notice tone="error">{error}</Notice>;
  if (!data) return <Spinner label={method === "brute" ? "Checking every recipe…" : "Searching…"} />;

  const pick = (id: number) => {
    setSelected(id);
    if (window.matchMedia("(max-width: 1023px)").matches) detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const rank = data.results.findIndex((r) => r.id === selected) + 1;

  return (
    <div className={`space-y-5 transition-opacity ${loading ? "opacity-60" : ""}`} aria-busy={loading}>
      <SpeedBanner method={method} ms={data.ms} searched={data.searched} otherMs={timeFor(method === "fast" ? "brute" : "fast", `${top}:${data.fridge.join("|")}`)} />
      {data.unknown.length > 0 && (
        <Notice tone="warn">
          We couldn’t find {data.unknown.map((u) => `“${u}”`).join(", ")} in any recipe, so {data.unknown.length === 1 ? "it was" : "they were"} left out.
        </Notice>
      )}
      {data.results.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-line bg-white px-6 py-12 text-center text-muted">
          No recipes use these ingredients. Try a more common one, like egg or onion.
        </div>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
          <section aria-label="Matching recipes" className="print:hidden">
            <h2 className="mb-3 text-sm font-semibold text-muted">
              Top {data.results.length} recipes for {data.fridge.join(", ")}
            </h2>
            <ol className="space-y-2">
              {data.results.map((r, i) => (
                <ResultItem key={r.id} recipe={r} rank={i + 1} active={r.id === selected} onSelect={() => pick(r.id)} />
              ))}
            </ol>
          </section>
          <div ref={detailRef} className="scroll-mt-4 lg:sticky lg:top-4">
            {selected !== null && <RecipeDetail id={selected} items={data.fridge} rank={rank} />}
          </div>
        </div>
      )}
    </div>
  );
}

function ResultItem({ recipe, rank, active, onSelect }: { recipe: RecipeSummary; rank: number; active: boolean; onSelect: () => void }) {
  return (
    <li>
      <button
        type="button"
        onClick={onSelect}
        aria-current={active ? "true" : undefined}
        className={`group w-full rounded-xl border px-4 py-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-leaf ${
          active ? "border-leaf bg-leaf-tint" : "border-line bg-white hover:border-leaf-light"
        }`}
      >
        <div className="flex items-start gap-3">
          <span
            className={`mt-0.5 grid size-6 shrink-0 place-items-center rounded-full text-xs font-bold tabular-nums ${
              active ? "bg-leaf text-white" : "bg-neutral-100 text-muted"
            }`}
          >
            {rank}
          </span>
          <div className="min-w-0 flex-1">
            <p className="font-semibold leading-snug text-ink">{recipe.name}</p>
            {recipe.rating !== null && (
              <div className="mt-1 text-xs">
                <Rating rating={recipe.rating} reviews={recipe.reviews} size={13} compact />
              </div>
            )}
            <p className="mt-1 text-sm text-muted">
              Uses <b className="font-semibold text-leaf-dark">{recipe.matched.join(", ")}</b>
            </p>
            <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
              <span className="inline-flex items-center gap-1">
                <BasketIcon width={14} height={14} />
                {recipe.missing === 0 ? "Just pantry staples to add" : `Needs ${recipe.missing} more`}
              </span>
              {recipe.ready_in && (
                <span className="inline-flex items-center gap-1">
                  <ClockIcon width={14} height={14} />
                  {recipe.ready_in}
                </span>
              )}
            </div>
          </div>
        </div>
      </button>
    </li>
  );
}

function SpeedBanner({ method, ms, searched, otherMs }: { method: Method; ms: number; searched: number; otherMs: number | null }) {
  const fast = method === "fast";
  const ratio = otherMs && ms > 0 ? (fast ? otherMs / ms : ms / otherMs) : null;
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-line bg-white px-4 py-3 text-sm print:hidden">
      <span className={`inline-flex items-center gap-1.5 font-semibold ${fast ? "text-leaf-dark" : "text-ink"}`}>
        {fast ? <BoltIcon width={16} height={16} /> : <ClockIcon width={16} height={16} />}
        {formatMs(ms)}
      </span>
      <span className="text-muted">
        {fast
          ? `Looked up only the recipes that share your ingredients, out of ${fmt(searched)}.`
          : `Checked all ${fmt(searched)} recipes one by one.`}
      </span>
      {ratio && ratio >= 1.05 && (
        <span className="ml-auto rounded-full bg-leaf-tint px-2.5 py-0.5 text-xs font-semibold text-leaf-dark">
          {fast ? `${fmt(Math.round(ratio))}× faster than Standard search` : `Fast search is ${fmt(Math.round(ratio))}× faster`}
        </span>
      )}
    </div>
  );
}

function EmptyState() {
  const steps = [
    { title: "Add what you have", text: "Type a few ingredients from your fridge or pantry." },
    { title: "See what you can make", text: "Recipes that use the most of them come first." },
    { title: "Cook or print", text: "Open any recipe for the full method, then print it." },
  ];
  return (
    <div className="rounded-2xl border border-line bg-white px-6 py-10 sm:px-10">
      <div className="mx-auto grid max-w-3xl gap-6 sm:grid-cols-3">
        {steps.map((s, i) => (
          <div key={s.title}>
            <span className="grid size-9 place-items-center rounded-full bg-leaf-tint text-sm font-bold text-leaf-dark">
              {i + 1}
            </span>
            <h3 className="mt-3 font-semibold text-ink">{s.title}</h3>
            <p className="mt-1 text-sm text-muted">{s.text}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
