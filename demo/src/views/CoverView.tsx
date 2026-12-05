import { fmt, formatMs, usePost, type CoverResponse, type Recipe } from "../api";
import { Card, EmptyFridge, Notice, RecipeLink, SectionTitle, Spinner } from "../components/ui";

export const COVER_MAX = 8;

export function CoverView({ items }: { items: string[] }) {
  const { data, error, loading } = usePost<CoverResponse>("/api/cover", { items }, items.join("|"), items.length > 0);

  if (!items.length) return <EmptyFridge what="find the fewest recipes that use everything in your fridge" />;
  if (error) return <Notice tone="error">{error}</Notice>;
  if (!data?.greedy || !data.exact) return <Spinner label="Covering your fridge…" />;

  const g = data.greedy.recipes.length;
  const e = data.exact.recipes.length;

  return (
    <div className={`space-y-5 transition-opacity ${loading ? "opacity-60" : ""}`}>
      <Card>
        <p className="max-w-3xl">
          Use up <b>every</b> item in the fridge with as few recipes as possible. That is the <b>set cover</b> problem: the fridge items are
          the universe and each recipe is a set. Add up to {COVER_MAX} items here.
        </p>
        <p className="mt-2 text-sm text-muted">
          {fmt(data.candidates ?? 0)} of {fmt(data.n ?? 0)} recipes use at least one fridge item.
        </p>
        {(data.uncoverable?.length ?? 0) > 0 && (
          <div className="mt-3">
            <Notice tone="warn">No recipe uses: {data.uncoverable!.join(", ")}. The covers below handle the rest.</Notice>
          </div>
        )}
        {data.unknown.length > 0 && (
          <div className="mt-3">
            <Notice tone="warn">Not in any recipe: {data.unknown.join(", ")}</Notice>
          </div>
        )}
        {g > 0 && e > 0 && (
          <div className="mt-3">
            {g === e ? (
              <Notice>Greedy found an optimal cover: {e} recipe{e === 1 ? "" : "s"}.</Notice>
            ) : (
              <Notice tone="warn">
                Greedy used {g} recipes; the optimum is {e}. Greedy is guaranteed to stay within ln|F| + 1 of optimal.
              </Notice>
            )}
          </div>
        )}
      </Card>
      <div className="grid gap-5 lg:grid-cols-2">
        <CoverCard
          title="Greedy"
          ms={data.greedy.ms}
          note="Repeatedly pick the recipe covering the most uncovered items"
          complexity="O(|F| · n · m)"
          recipes={data.greedy.recipes}
        />
        <CoverCard
          title="Exact"
          ms={data.exact.ms}
          note={`Tried ${fmt(data.exact.subsets_checked)} combinations of ${data.exact.distinct_overlaps} distinct recipe overlaps`}
          complexity="exponential in |F|"
          recipes={data.exact.recipes}
        />
      </div>
    </div>
  );
}

function CoverCard({ title, ms, note, complexity, recipes }: { title: string; ms: number; note: string; complexity: string; recipes: Recipe[] }) {
  return (
    <Card>
      <SectionTitle hint={<span className="font-mono">{complexity}</span>}>
        {title}: {recipes.length} recipe{recipes.length === 1 ? "" : "s"} in {formatMs(ms)}
      </SectionTitle>
      <p className="mb-3 text-sm text-muted">{note}</p>
      <ol className="space-y-3">
        {recipes.map((r, i) => (
          <li key={r.id} className="rounded-xl bg-leaf-tint px-4 py-3">
            <div className="flex flex-wrap items-baseline gap-x-2">
              <span className="text-sm font-semibold text-muted">{i + 1}.</span>
              <RecipeLink recipe={r} />
              <span className="text-xs text-muted">
                #{r.id} · {r.ingredients.length} ingredients
              </span>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-1 text-xs">
              <span className="mr-1 text-muted">uses up</span>
              {r.covers?.map((c) => (
                <span key={c} className="rounded-full bg-tomato px-2 py-0.5 font-semibold text-white">
                  {c}
                </span>
              ))}
            </div>
          </li>
        ))}
      </ol>
    </Card>
  );
}
