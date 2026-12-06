import { useEffect, useRef, useState } from "react";
import { formatMs, useCover, type CoverMethod } from "../api";
import { RecipeDetail } from "../components/RecipeDetail";
import { BasketIcon, ClockIcon, Notice, Spinner } from "../components/ui";
import { ResultItem } from "./SearchView";

type Props = {
  items: string[];
  method: CoverMethod;
  /** Whether the API has this set cover method (set_cover.py is in the project). */
  available: boolean;
};

/** Set cover: the fewest recipes that together use everything in the fridge. */
export function CoverView({ items, method, available }: Props) {
  const { data, error, loading } = useCover(items, method, available);
  const [selected, setSelected] = useState<number | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);

  useEffect(() => setSelected(data?.results[0]?.id ?? null), [data]);

  if (!available) return <ComingSoon />;
  if (!items.length) {
    return (
      <div className="rounded-2xl border border-line bg-white px-6 py-10 text-center text-muted">
        Add what’s in your fridge to find the fewest recipes that use all of it.
      </div>
    );
  }
  if (error) return <Notice tone="error">{error}</Notice>;
  if (!data) return <Spinner label={method === "exact_cover" ? "Trying every combination…" : "Picking recipes…"} />;

  const left = data.fridge.filter((f) => !data.covered.includes(f));
  const pick = (id: number) => {
    setSelected(id);
    if (window.matchMedia("(max-width: 1023px)").matches) detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  };

  return (
    <div className={`space-y-5 transition-opacity ${loading ? "opacity-60" : ""}`} aria-busy={loading}>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl border border-line bg-white px-4 py-3 text-sm print:hidden">
        <span className="inline-flex items-center gap-1.5 font-semibold text-ink">
          <ClockIcon width={16} height={16} />
          {formatMs(data.ms)}
        </span>
        <span className="text-muted">
          {data.results.length} {data.results.length === 1 ? "recipe uses" : "recipes together use"} {data.covered.length} of your{" "}
          {data.fridge.length} ingredients{left.length ? ` (none use ${left.join(", ")})` : ""}.
        </span>
      </div>
      {data.results.length > 0 && (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
          <section aria-label="Recipes that use up your fridge" className="print:hidden">
            <h2 className="mb-3 text-sm font-semibold text-muted">Cook these to use up {data.covered.join(", ")}</h2>
            <ol className="space-y-2">
              {data.results.map((r, i) => (
                <ResultItem key={r.id} recipe={r} rank={i + 1} active={r.id === selected} onSelect={() => pick(r.id)} />
              ))}
            </ol>
          </section>
          <div ref={detailRef} className="scroll-mt-4 lg:sticky lg:top-4">
            {selected !== null && <RecipeDetail id={selected} items={data.fridge} rank={data.results.findIndex((r) => r.id === selected) + 1} />}
          </div>
        </div>
      )}
    </div>
  );
}

function ComingSoon() {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-white px-6 py-10 sm:px-10">
      <div className="mx-auto max-w-2xl text-center">
        <span className="mx-auto grid size-10 place-items-center rounded-full bg-leaf-tint text-leaf-dark">
          <BasketIcon width={20} height={20} />
        </span>
        <h2 className="mt-3 text-lg font-semibold text-ink">Coming soon: use up your whole fridge</h2>
        <p className="mt-2 text-muted">
          Find the fewest recipes that, cooked together, use every ingredient you have. This is the set cover problem: the exact
          answer tries combinations of recipes, and the greedy one picks the recipe that uses the most leftovers, round by round.
        </p>
      </div>
    </div>
  );
}
