import { useEffect, useState } from "react";

export type Recipe = {
  id: number;
  name: string;
  score: number;
  ingredients: string[];
  matched: string[];
  missing: number;
  in_exact?: boolean;
  covers?: string[];
};

export type Status = { ready: boolean; stage: string; error: string | null; n: number; recipes?: number };

export type MatchResponse = {
  fridge: string[];
  unknown: string[];
  methods: { key: string; name: string; complexity: string; ms: number }[];
  results: Recipe[];
  identical: boolean;
  touched?: number;
  n?: number;
};

export type SimilarResponse = {
  fridge: string[];
  unknown: string[];
  setting?: string;
  bands?: number;
  rows?: number;
  threshold?: number;
  candidates?: number;
  n?: number;
  recall?: number;
  speedup?: number | null;
  exact?: { ms: number; results: Recipe[] };
  lsh?: { ms: number; results: Recipe[] };
};

export type CoverResponse = {
  fridge: string[];
  unknown: string[];
  uncoverable?: string[];
  candidates?: number;
  n?: number;
  greedy?: { ms: number; recipes: Recipe[] };
  exact?: { ms: number; recipes: Recipe[]; subsets_checked: number; distinct_overlaps: number };
};

export type Stats = {
  source: string;
  recipes: number;
  rows_requested: number;
  parse_failures: number;
  duplicate_ids: number;
  empty_recipes: number;
  distinct_before: number;
  distinct_after: number;
  singletons_before: number;
  singletons_after: number;
  staple_mentions_removed: number;
  avg_ingredients_before: number;
  avg_ingredients_after: number;
  top_ingredients: { name: string; recipes: number; share: number }[];
  size_histogram: { size: number; recipes: number }[];
  examples: { raw: string; clean: string; count: number }[];
  staples: string[];
  builds: Record<string, number>;
};

async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const res = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal,
  });
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      detail = (await res.json()).detail ?? detail;
    } catch {
      /* keep status text */
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const getJSON = <T,>(path: string, signal?: AbortSignal) => request<T>(path, undefined, signal);

/** POSTs `body` to `path` whenever `key` changes (debounced), cancelling stale requests. */
export function usePost<T>(path: string, body: unknown, key: string, enabled = true) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!enabled) {
      setData(null);
      setError(null);
      setLoading(false);
      return;
    }
    const ctrl = new AbortController();
    setLoading(true);
    const timer = setTimeout(() => {
      request<T>(path, body, ctrl.signal)
        .then((d) => {
          setData(d);
          setError(null);
        })
        .catch((e: Error) => {
          if (e.name !== "AbortError") setError(e.message);
        })
        .finally(() => {
          if (!ctrl.signal.aborted) setLoading(false);
        });
    }, 200);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, key, enabled]);

  return { data, error, loading };
}

export function formatMs(ms: number): string {
  if (ms >= 100) return `${ms.toFixed(0)} ms`;
  if (ms >= 10) return `${ms.toFixed(1)} ms`;
  if (ms >= 1) return `${ms.toFixed(2)} ms`;
  return `${ms.toPrecision(2)} ms`;
}

export const fmt = (n: number) => n.toLocaleString("en-US");

/** Food.com recipe page. Food.com redirects any slug ending in -<id> to the right recipe. */
export function foodComUrl(r: { id: number; name: string }): string {
  const slug = r.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "recipe";
  return `https://www.food.com/recipe/${slug}-${r.id}`;
}
