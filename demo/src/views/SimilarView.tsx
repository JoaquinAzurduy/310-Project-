import { useState } from "react";
import { fmt, formatMs, usePost, type SimilarResponse } from "../api";
import { Card, EmptyFridge, Notice, RecipeRow, SectionTitle, Spinner, Stat } from "../components/ui";

const MAX = 4;
const SETTINGS = [
  { key: "40x3", label: "40 × 3", note: "fastest" },
  { key: "20x2", label: "20 × 2", note: "" },
  { key: "32x2", label: "32 × 2", note: "balanced" },
  { key: "64x2", label: "64 × 2", note: "most accurate" },
];

export function SimilarView({ items }: { items: string[] }) {
  const [setting, setSetting] = useState("32x2");
  const tooMany = items.length > MAX;
  const { data, error, loading } = usePost<SimilarResponse>(
    "/api/similar",
    { items, k: 10, setting },
    `${items.join("|")}#${setting}`,
    items.length > 0 && !tooMany,
  );

  const picker = (
    <fieldset className="flex flex-wrap items-center gap-2">
      <legend className="mb-2 w-full text-sm font-semibold text-muted">LSH setting (bands × rows per band)</legend>
      {SETTINGS.map((s) => (
        <label
          key={s.key}
          className={`cursor-pointer rounded-full border px-4 py-1.5 text-sm font-semibold has-focus-visible:outline-2 has-focus-visible:outline-leaf ${
            setting === s.key ? "border-leaf bg-leaf text-white" : "border-line bg-white hover:border-leaf"
          }`}
        >
          <input type="radio" name="lsh" value={s.key} checked={setting === s.key} onChange={() => setSetting(s.key)} className="sr-only" />
          {s.label}
          {s.note && <span className={`ml-1.5 font-normal ${setting === s.key ? "text-white/80" : "text-muted"}`}>{s.note}</span>}
        </label>
      ))}
    </fieldset>
  );

  if (!items.length) return <EmptyFridge what="compare exact Jaccard search with MinHash + LSH" />;
  if (tooMany) return <Notice tone="warn">Similarity search takes up to {MAX} ingredients. Remove some, or try the “Use up my fridge” tab.</Notice>;
  if (error) return <Notice tone="error">{error}</Notice>;
  if (!data?.exact || !data.lsh) return <Spinner label="Hashing and comparing…" />;

  const exactIds = new Set(data.exact.results.map((r) => r.id));

  return (
    <div className={`space-y-5 transition-opacity ${loading ? "opacity-60" : ""}`}>
      <Card>
        <div className="flex flex-wrap items-end justify-between gap-4">
          {picker}
          <p className="text-sm text-muted">
            Recipes with Jaccard ≈ {data.threshold} have a 50% chance of becoming candidates.
          </p>
        </div>
        <div className="mt-5 grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Exact Jaccard" value={formatMs(data.exact.ms)} sub={`scores all ${fmt(data.n ?? 0)}`} />
          <Stat label="MinHash + LSH" value={formatMs(data.lsh.ms)} sub={`re-scores ${fmt(data.candidates ?? 0)} candidates`} accent />
          <Stat label="Speedup" value={data.speedup ? `${data.speedup}×` : "–"} />
          <Stat label="Recall@10" value={`${Math.round((data.recall ?? 0) * 100)}%`} sub="of the true top 10 found" />
        </div>
      </Card>
      {data.unknown.length > 0 && <Notice tone="warn">Not in any recipe: {data.unknown.join(", ")}</Notice>}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <SectionTitle hint="J = |F ∩ R| / |F ∪ R|">Exact Jaccard top 10</SectionTitle>
          <ol>
            {data.exact.results.map((r, i) => (
              <RecipeRow key={r.id} recipe={r} rank={i + 1} badge={<JBadge j={r.score} />} />
            ))}
          </ol>
        </Card>
        <Card>
          <SectionTitle hint="exact Jaccard on candidates only">LSH top 10</SectionTitle>
          {data.lsh.results.length ? (
            <ol>
              {data.lsh.results.map((r, i) => {
                const miss = !exactIds.has(r.id);
                return (
                  <RecipeRow
                    key={r.id}
                    recipe={r}
                    rank={i + 1}
                    muted={miss && r.score < (data.exact!.results.at(-1)?.score ?? 0)}
                    badge={
                      <>
                        <JBadge j={r.score} />
                        {miss && <span className="rounded bg-tomato-tint px-1.5 text-xs font-semibold text-tomato">not in exact list</span>}
                      </>
                    }
                  />
                );
              })}
            </ol>
          ) : (
            <p className="text-muted">LSH found no candidates for this fridge. Try a setting with fewer rows per band.</p>
          )}
        </Card>
      </div>
    </div>
  );
}

function JBadge({ j }: { j: number }) {
  return <span className="rounded bg-leaf-tint px-1.5 text-xs font-semibold text-leaf-dark tabular-nums">J = {j.toFixed(2)}</span>;
}
