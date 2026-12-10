import { useEffect, useState } from "react";

/** brute: Algorithm 1 (checks every recipe). lsh: Algorithms 2-4 (MinHash + LSH). */
export type Method = "brute" | "lsh";

export type Status = {
  ready: boolean;
  stage: string;
  error: string | null;
  max_fridge: number;
  recipes?: number;
  bands?: number;
  rows?: number;
  hashes?: number;
  lsh_build_s?: number;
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
  /** Jaccard similarity with the fridge. */
  score: number;
} & Stars;

/** What each algorithm did, for the step-by-step panel. */
export type Steps = {
  // brute force
  checked?: number;
  lookups?: number;
  // LSH
  hashes?: number;
  bands?: number;
  rows?: number;
  signature?: number[];
  candidates?: number;
  indexed?: number;
};

export type SearchResponse = {
  fridge: string[];
  unknown: string[];
  method: Method;
  searched: number;
  ms: number;
  steps: Steps;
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
