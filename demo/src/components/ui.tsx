import type { ReactNode } from "react";
import { foodComUrl, type Recipe } from "../api";

/** Recipe name linking to its Food.com page in a new tab. */
export function RecipeLink({ recipe }: { recipe: Recipe }) {
  return (
    <a
      href={foodComUrl(recipe)}
      target="_blank"
      rel="noopener noreferrer"
      className="group inline-flex items-baseline gap-1 font-semibold text-ink underline-offset-2 hover:text-leaf-dark hover:underline focus-visible:rounded focus-visible:outline-2 focus-visible:outline-leaf"
    >
      {recipe.name}
      <span aria-hidden className="text-xs text-muted group-hover:text-leaf-dark">
        ↗
      </span>
      <span className="sr-only">(opens on Food.com in a new tab)</span>
    </a>
  );
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <section className={`rounded-2xl border border-line bg-white p-5 shadow-sm ${className}`}>{children}</section>;
}

export function Stat({ label, value, sub, accent = false }: { label: string; value: ReactNode; sub?: ReactNode; accent?: boolean }) {
  return (
    <div className="rounded-xl bg-leaf-tint px-4 py-3">
      <div className="text-xs font-semibold tracking-wide text-muted uppercase">{label}</div>
      <div className={`mt-1 text-2xl font-bold tabular-nums ${accent ? "text-tomato" : "text-leaf-dark"}`}>{value}</div>
      {sub && <div className="mt-0.5 text-sm text-muted">{sub}</div>}
    </div>
  );
}

export function Notice({ tone = "info", children }: { tone?: "info" | "warn" | "error"; children: ReactNode }) {
  const styles = {
    info: "bg-leaf-tint text-leaf-dark",
    warn: "bg-tomato-tint text-tomato",
    error: "bg-tomato-tint text-tomato font-semibold",
  }[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={`rounded-xl px-4 py-3 text-sm ${styles}`}>
      {children}
    </div>
  );
}

export function SectionTitle({ children, hint }: { children: ReactNode; hint?: ReactNode }) {
  return (
    <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
      <h3 className="text-lg font-bold text-leaf-dark">{children}</h3>
      {hint && <span className="text-sm text-muted">{hint}</span>}
    </div>
  );
}

/** One recipe row: fridge items it uses in green, the rest grey. */
export function RecipeRow({ recipe, rank, badge, muted = false }: { recipe: Recipe; rank: number; badge?: ReactNode; muted?: boolean }) {
  const matched = new Set(recipe.matched);
  const shown = recipe.ingredients.slice(0, 8);
  const hidden = recipe.ingredients.length - shown.length;
  return (
    <li className={`flex gap-3 border-b border-line py-3 last:border-0 ${muted ? "opacity-60" : ""}`}>
      <span className="w-6 shrink-0 pt-0.5 text-right text-sm font-semibold text-muted tabular-nums">{rank}</span>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <RecipeLink recipe={recipe} />
          <span className="text-xs text-muted">#{recipe.id}</span>
          {badge}
        </div>
        <div className="mt-1.5 flex flex-wrap gap-1">
          {shown.map((ing) => (
            <span
              key={ing}
              className={`rounded-full px-2 py-0.5 text-xs ${matched.has(ing) ? "bg-leaf font-semibold text-white" : "bg-neutral-100 text-muted"}`}
            >
              {ing}
            </span>
          ))}
          {hidden > 0 && <span className="px-1 text-xs text-muted">+{hidden} more</span>}
        </div>
      </div>
      <div className="shrink-0 text-right">
        <div className="text-sm font-bold text-leaf-dark tabular-nums">{recipe.matched.length} used</div>
        <div className="text-xs text-muted">{recipe.missing} to buy</div>
      </div>
    </li>
  );
}

export function Spinner({ label }: { label: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-8 text-muted">
      <span className="size-5 animate-spin rounded-full border-2 border-leaf-light border-t-leaf" aria-hidden />
      {label}
    </div>
  );
}

export function EmptyFridge({ what }: { what: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-white px-6 py-12 text-center text-muted">
      Add ingredients above, or pick an example fridge, to {what}.
    </div>
  );
}
