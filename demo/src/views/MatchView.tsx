import { fmt, formatMs, usePost, type MatchResponse } from "../api";
import { Card, EmptyFridge, Notice, RecipeRow, SectionTitle, Spinner } from "../components/ui";

const MAX = 4;
const COLORS: Record<string, string> = { brute: "bg-char", inverted: "bg-leaf", combo: "bg-tomato" };

/** Bar length on a log scale from 0.01 ms to 100 ms, so 0.05 ms and 30 ms both stay visible. */
const logWidth = (ms: number) => Math.min(100, Math.max(3, ((Math.log10(Math.max(ms, 0.01)) + 2) / 4) * 100));

export function MatchView({ items }: { items: string[] }) {
  const tooMany = items.length > MAX;
  const { data, error, loading } = usePost<MatchResponse>("/api/match", { items, k: 10 }, items.join("|"), items.length > 0 && !tooMany);

  if (!items.length) return <EmptyFridge what="rank recipes by how many fridge items they use" />;
  if (tooMany) return <Notice tone="warn">Exact matching takes up to {MAX} ingredients. Remove some, or try the “Use up my fridge” tab.</Notice>;
  if (error) return <Notice tone="error">{error}</Notice>;
  if (!data) return <Spinner label="Ranking recipes…" />;

  const brute = data.methods.find((m) => m.key === "brute")?.ms ?? 0;

  return (
    <div className={`grid gap-5 transition-opacity lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] ${loading ? "opacity-60" : ""}`}>
      <div className="space-y-5">
        <Card>
          <SectionTitle hint="median of repeated runs, log scale">Query time per method</SectionTitle>
          <ul className="space-y-4">
            {data.methods.map((m) => (
              <li key={m.key}>
                <div className="flex items-baseline justify-between gap-2">
                  <span className="font-semibold">{m.name}</span>
                  <span className="font-bold tabular-nums">{formatMs(m.ms)}</span>
                </div>
                <div className="mt-1 h-3 overflow-hidden rounded-full bg-neutral-100" aria-hidden>
                  <div className={`h-full rounded-full ${COLORS[m.key]}`} style={{ width: `${logWidth(m.ms)}%` }} />
                </div>
                <div className="mt-1 flex justify-between text-xs text-muted">
                  <span className="font-mono">{m.complexity}</span>
                  {m.key !== "brute" && m.ms > 0 && <span>{fmt(Math.round(brute / m.ms))}× faster than brute force</span>}
                </div>
              </li>
            ))}
          </ul>
        </Card>
        <Card>
          <SectionTitle>Why the indexes win</SectionTitle>
          <ul className="list-disc space-y-2 pl-5 text-sm">
            <li>
              Brute force scores all <b>{fmt(data.n ?? 0)}</b> recipes.
            </li>
            <li>
              The inverted index only touches the <b>{fmt(data.touched ?? 0)}</b> recipes that share a fridge item.
            </li>
            <li>The combination index looks up at most {2 ** data.fridge.length - 1} precomputed ingredient subsets, whatever the number of recipes.</li>
          </ul>
          <div className="mt-4">
            {data.identical ? (
              <Notice>All three methods returned the same top {data.results.length} recipes.</Notice>
            ) : (
              <Notice tone="warn">The methods disagreed on the top {data.results.length}. Check tie-breaking.</Notice>
            )}
          </div>
        </Card>
      </div>
      <Card>
        <SectionTitle hint="most fridge items used, then fewest ingredients">Top {data.results.length} recipes</SectionTitle>
        {data.unknown.length > 0 && (
          <div className="mb-3">
            <Notice tone="warn">Not in any recipe: {data.unknown.join(", ")}</Notice>
          </div>
        )}
        {data.results.length ? (
          <ol>
            {data.results.map((r, i) => (
              <RecipeRow key={r.id} recipe={r} rank={i + 1} />
            ))}
          </ol>
        ) : (
          <p className="text-muted">No recipe uses any of these ingredients.</p>
        )}
      </Card>
    </div>
  );
}
