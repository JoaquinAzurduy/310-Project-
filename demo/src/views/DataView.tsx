import { useEffect, useState } from "react";
import { fmt, getJSON, type Stats } from "../api";
import { Card, Notice, SectionTitle, Spinner, Stat } from "../components/ui";

export function DataView() {
  const [s, setS] = useState<Stats | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getJSON<Stats>("/api/stats").then(setS).catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <Notice tone="error">{error}</Notice>;
  if (!s) return <Spinner label="Loading dataset stats…" />;

  const topMax = s.top_ingredients[0]?.recipes ?? 1;
  const histMax = Math.max(...s.size_histogram.map((h) => h.recipes), 1);
  const b = s.builds;

  return (
    <div className="space-y-5">
      <Card>
        <SectionTitle hint={`first ${fmt(s.rows_requested)} recipes of ${s.source}`}>What cleaning did</SectionTitle>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Stat label="Recipes loaded" value={fmt(s.recipes)} sub={`${fmt(s.duplicate_ids)} duplicate IDs, ${fmt(s.parse_failures)} unparseable rows skipped`} />
          <Stat
            label="Distinct ingredients"
            value={fmt(s.distinct_after)}
            sub={`down from ${fmt(s.distinct_before)} raw strings (−${Math.round((1 - s.distinct_after / s.distinct_before) * 100)}%)`}
          />
          <Stat label="Used only once" value={fmt(s.singletons_after)} sub={`down from ${fmt(s.singletons_before)}`} accent />
          <Stat label="Staples removed" value={fmt(s.staple_mentions_removed)} sub={`avg ${s.avg_ingredients_before} → ${s.avg_ingredients_after} ingredients per recipe`} />
        </div>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <SectionTitle hint="share of recipes, after cleaning">Most common ingredients</SectionTitle>
          <ul className="space-y-2">
            {s.top_ingredients.map((t) => (
              <li key={t.name} className="grid grid-cols-[9rem_1fr_3.5rem] items-center gap-3 text-sm">
                <span className="truncate font-medium" title={t.name}>
                  {t.name}
                </span>
                <span className="h-3 overflow-hidden rounded-full bg-neutral-100" aria-hidden>
                  <span className="block h-full rounded-full bg-leaf" style={{ width: `${(t.recipes / topMax) * 100}%` }} />
                </span>
                <span className="text-right tabular-nums text-muted">{(t.share * 100).toFixed(1)}%</span>
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <SectionTitle hint="after removing staples">Ingredients per recipe</SectionTitle>
          <div className="flex h-56 items-end gap-1.5" role="img" aria-label="Histogram of ingredients per recipe">
            {s.size_histogram.map((h) => (
              <div key={h.size} className="flex h-full flex-1 flex-col justify-end">
                <div className="rounded-t bg-leaf" style={{ height: `${(h.recipes / histMax) * 100}%` }} title={`${h.size}: ${fmt(h.recipes)} recipes`} />
              </div>
            ))}
          </div>
          <div className="mt-1 flex gap-1.5 text-center text-xs text-muted">
            {s.size_histogram.map((h) => (
              <span key={h.size} className="flex-1">
                {h.size === 15 ? "15+" : h.size}
              </span>
            ))}
          </div>
          <p className="mt-3 text-sm text-muted">
            A 3-item fridge against a typical recipe this size rarely tops Jaccard 0.3–0.4, which is why the LSH settings use 2–3 rows per band.
          </p>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card>
          <SectionTitle hint="most frequent rewrites">Normalization examples</SectionTitle>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-muted">
                <th className="pb-2 font-semibold">Raw string</th>
                <th className="pb-2 font-semibold">Becomes</th>
                <th className="pb-2 text-right font-semibold">Times</th>
              </tr>
            </thead>
            <tbody>
              {s.examples.map((e) => (
                <tr key={e.raw} className="border-t border-line">
                  <td className="py-1.5 text-muted">{e.raw}</td>
                  <td className="py-1.5 font-medium">
                    {e.clean}
                    {s.staples.includes(e.clean) && <span className="ml-2 rounded bg-tomato-tint px-1.5 text-xs font-semibold text-tomato">staple, removed</span>}
                  </td>
                  <td className="py-1.5 text-right tabular-nums">{fmt(e.count)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>

        <Card>
          <SectionTitle hint="one-time cost when the server starts">Index build times</SectionTitle>
          <table className="w-full text-sm">
            <tbody>
              <BuildRow label="Inverted index" value={`${b.inverted_index_s} s`} />
              <BuildRow label="Combination index (subsets up to 4)" value={`${b.combination_index_s} s · ${fmt(b.combination_keys)} keys`} />
              <BuildRow label="MinHash + LSH, 40 × 3" value={`${b.lsh_40x3_s} s`} />
              <BuildRow label="MinHash + LSH, 20 × 2" value={`${b.lsh_20x2_s} s`} />
              <BuildRow label="MinHash + LSH, 32 × 2" value={`${b.lsh_32x2_s} s`} />
              <BuildRow label="MinHash + LSH, 64 × 2" value={`${b.lsh_64x2_s} s`} />
              <BuildRow label="Total, including loading and cleaning" value={`${b.total_s} s`} strong />
            </tbody>
          </table>
          <div className="mt-4">
            <div className="mb-1.5 text-sm font-semibold text-muted">Staples removed before indexing</div>
            <div className="flex flex-wrap gap-1">
              {s.staples.map((x) => (
                <span key={x} className="rounded-full bg-neutral-100 px-2 py-0.5 text-xs text-muted">
                  {x}
                </span>
              ))}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}

function BuildRow({ label, value, strong = false }: { label: string; value: string; strong?: boolean }) {
  return (
    <tr className="border-t border-line first:border-0">
      <td className={`py-1.5 ${strong ? "font-semibold" : ""}`}>{label}</td>
      <td className={`py-1.5 text-right tabular-nums ${strong ? "font-semibold" : "text-muted"}`}>{value}</td>
    </tr>
  );
}
