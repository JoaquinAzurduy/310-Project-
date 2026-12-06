import { useEffect, useState } from "react";

/** brute/index/fast: most fridge items used (same top k). jaccard/lsh: most similar recipes. */
export type Method = "brute" | "index" | "fast" | "jaccard" | "lsh";
/** Set cover: fewest recipes that together use the whole fridge. */
export type CoverMethod = "greedy" | "exact_cover";

export type Status = {
  ready: boolean;
  stage: string;
  error: string | null;
  max_fridge: number;
  recipes?: number;
  min_rating?: number | null;
  ratings_loaded?: boolean;
  ratings_note?: string | null;
  lsh_available?: boolean;
  lsh_ready?: boolean;
  similar_stage?: string;
  lsh_bands?: number | null;
  lsh_rows?: number | null;
  cover_methods?: CoverMethod[];
};

type Stars = { rating: number | null; reviews: number };

export type RecipeSummary = {
  id: number;
  name: string;
  description: string;
  ingredients: string[];
  matched: string[];
  missing: number;
  ready_in: string | null;
  tags: string[];
  /** The method's own score (Jaccard similarity for jaccard/lsh). */
  score?: number;
} & Stars;

export type SearchResponse = {
  fridge: string[];
  unknown: string[];
  method: Method;
  searched: number;
  ms: number;
  results: RecipeSummary[];
  /** Recipes the method actually scored (index, lsh). */
  candidates?: number;
  /** LSH only: how many results score at least as high as the exact k-th best. */
  recall?: { found: number; of: number };
};

export type CoverResponse = {
  fridge: string[];
  unknown: string[];
  method: CoverMethod;
  searched: number;
  ms: number;
  covered: string[];
  results: RecipeSummary[];
};

export type RecipeDetail = {
  id: number;
  name: string;
  description: string;
  servings: number | null;
  serving_size: string;
  ready_in: string | null;
  tags: string[];
  ingredients: { text: string; have: boolean }[];
  steps: string[];
} & Stars;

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

/** Runs `load` whenever `key` changes (debounced), cancelling stale requests. */
function useRequest<T>(load: (signal: AbortSignal) => Promise<T>, key: string, enabled: boolean) {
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
      load(ctrl.signal)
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
    }, 150);
    return () => {
      clearTimeout(timer);
      ctrl.abort();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, enabled]);

  return { data, error, loading };
}

export const useSearch = (items: string[], method: Method, top: number) =>
  useRequest<SearchResponse>((s) => request("/api/search", { items, method, k: top }, s), `${method}|${top}|${items.join("|")}`, items.length > 0);

export const useCover = (items: string[], method: CoverMethod, enabled: boolean) =>
  useRequest<CoverResponse>((s) => request("/api/cover", { items, method }, s), `${method}|${items.join("|")}`, enabled && items.length > 0);

export const useRecipe =(id: number | null, items: string[]) =>
  useRequest<RecipeDetail>(
    (s) => getJSON(`/api/recipe/${id}?have=${encodeURIComponent(items.join(","))}`, s),
    `${id}|${items.join("|")}`,
    id !== null,
  );

export function formatMs(ms: number): string {
  if (ms >= 1000) return `${(ms / 1000).toFixed(2)} s`;
  if (ms >= 100) return `${ms.toFixed(0)} ms`;
  if (ms >= 10) return `${ms.toFixed(1)} ms`;
  if (ms >= 1) return `${ms.toFixed(2)} ms`;
  return `${ms.toPrecision(2)} ms`;
}

export const fmt = (n: number) => n.toLocaleString("en-US");

/** Food.com recipe page, for the source credit. Food.com redirects any slug ending in -<id>. */
export function foodComUrl(r: { id: number; name: string }): string {
  const slug = r.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "recipe";
  return `https://www.food.com/recipe/${slug}-${r.id}`;
}
