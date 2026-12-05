import type { ReactNode, SVGProps } from "react";

/* ---- Icons (inline so the page has no icon dependency) ---- */
type IconProps = SVGProps<SVGSVGElement>;
const base = (p: IconProps) => ({
  width: 20,
  height: 20,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 2,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  "aria-hidden": true,
  ...p,
});
export const FridgeIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <rect x="5" y="2" width="14" height="20" rx="2.5" />
    <path d="M5 10h14M9 5.5v2M9 13.5v3" />
  </svg>
);
export const ClockIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <circle cx="12" cy="12" r="9" />
    <path d="M12 7v5l3 2" />
  </svg>
);
export const UsersIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <circle cx="9" cy="8" r="3.5" />
    <path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M21.5 20a6.5 6.5 0 0 0-4-6" />
  </svg>
);
export const CheckIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <path d="m5 12.5 4.5 4.5L19 7.5" />
  </svg>
);
export const PrinterIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <path d="M7 9V3h10v6M7 17H4.5A1.5 1.5 0 0 1 3 15.5v-5A1.5 1.5 0 0 1 4.5 9h15a1.5 1.5 0 0 1 1.5 1.5v5a1.5 1.5 0 0 1-1.5 1.5H17" />
    <rect x="7" y="14" width="10" height="7" rx="1" />
  </svg>
);
export const BoltIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <path d="M13 2 4 14h7l-1 8 9-12h-7z" />
  </svg>
);
export const ListIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <path d="M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01" />
  </svg>
);
export const BasketIcon = (p: IconProps) => (
  <svg {...base(p)}>
    <path d="M3 10h18l-1.8 9.2a1.5 1.5 0 0 1-1.5 1.3H6.3a1.5 1.5 0 0 1-1.5-1.3zM8 10l3-6M16 10l-3-6" />
  </svg>
);

export const StarIcon = (p: IconProps) => (
  <svg {...base({ fill: "currentColor", stroke: "none", ...p })}>
    <path d="m12 2.5 2.9 6 6.6.9-4.8 4.6 1.2 6.5L12 17.4l-5.9 3.1 1.2-6.5L2.5 9.4l6.6-.9z" />
  </svg>
);

/* ---- Building blocks ---- */
/** Average star rating, e.g. "★★★★☆ 4.3 (27 reviews)". Five stars, filled to the rating. */
export function Rating({ rating, reviews, size = 14, compact = false }: { rating: number | null; reviews: number; size?: number; compact?: boolean }) {
  if (rating === null) return null;
  const label = `Rated ${rating.toFixed(1)} out of 5 from ${reviews} ${reviews === 1 ? "review" : "reviews"}`;
  return (
    <span className="inline-flex items-center gap-1.5" role="img" aria-label={label}>
      <span className="relative inline-flex" aria-hidden>
        <span className="flex text-line">
          {[0, 1, 2, 3, 4].map((i) => (
            <StarIcon key={i} width={size} height={size} />
          ))}
        </span>
        <span className="absolute inset-y-0 left-0 flex overflow-hidden text-star" style={{ width: `${(rating / 5) * 100}%` }}>
          {[0, 1, 2, 3, 4].map((i) => (
            <StarIcon key={i} width={size} height={size} className="shrink-0" />
          ))}
        </span>
      </span>
      <span aria-hidden className="font-semibold text-ink tabular-nums">
        {rating.toFixed(1)}
      </span>
      <span aria-hidden className="text-muted">
        {compact ? `(${reviews})` : `(${reviews} ${reviews === 1 ? "review" : "reviews"})`}
      </span>
    </span>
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

export function Spinner({ label }: { label: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-8 text-muted">
      <span className="size-5 animate-spin rounded-full border-2 border-leaf-light border-t-leaf" aria-hidden />
      {label}
    </div>
  );
}

export function Pill({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "leaf" }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium ${
        tone === "leaf" ? "bg-leaf-tint text-leaf-dark" : "bg-neutral-100 text-muted"
      }`}
    >
      {children}
    </span>
  );
}
