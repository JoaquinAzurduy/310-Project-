import { foodComUrl, useRecipe } from "../api";
import { CheckIcon, ClockIcon, ListIcon, Notice, Pill, PrinterIcon, Rating, Spinner, UsersIcon } from "./ui";

/** The full recipe, shown in the page: ingredients (with what you already have) and steps. */
export function RecipeDetail({ id, items, rank }: { id: number; items: string[]; rank: number }) {
  const { data, error, loading } = useRecipe(id, items);

  if (error) return <Notice tone="error">Couldn’t open this recipe: {error}</Notice>;
  if (!data || data.id !== id) return <Spinner label="Opening recipe…" />;

  const have = data.ingredients.filter((i) => i.have).length;

  return (
    <article
      aria-labelledby="recipe-title"
      className={`rounded-2xl border border-line bg-white shadow-sm transition-opacity print:border-0 print:shadow-none ${loading ? "opacity-60" : ""}`}
    >
      <header className="border-b border-line p-6 sm:p-8 print:px-0">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <p className="text-xs font-semibold tracking-wide text-leaf uppercase print:hidden">
              {rank === 1 ? "Best match" : `Match #${rank}`}
            </p>
            <h2 id="recipe-title" className="mt-1 text-2xl font-bold text-ink sm:text-3xl">
              {data.name}
            </h2>
            {data.rating !== null && (
              <div className="mt-2 text-sm">
                <Rating rating={data.rating} reviews={data.reviews} size={18} />
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={() => window.print()}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl border border-line bg-white px-4 py-2 text-sm font-semibold text-ink hover:border-leaf hover:text-leaf-dark focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-leaf print:hidden"
          >
            <PrinterIcon width={18} height={18} />
            Print recipe
          </button>
        </div>
        {data.description && <p className="mt-3 max-w-prose text-muted">{data.description}</p>}

        <dl className="mt-5 flex flex-wrap gap-x-6 gap-y-2 text-sm">
          {data.ready_in && (
            <Meta icon={<ClockIcon width={18} height={18} />} label="Time">
              {data.ready_in}
            </Meta>
          )}
          {data.servings && (
            <Meta icon={<UsersIcon width={18} height={18} />} label="Serves">
              {data.servings} {data.servings === 1 ? "serving" : "servings"}
            </Meta>
          )}
          <Meta icon={<ListIcon width={18} height={18} />} label="Ingredients">
            {data.ingredients.length} ingredients
          </Meta>
          {items.length > 0 && (
            <Meta icon={<CheckIcon width={18} height={18} />} label="From your fridge">
              {have} in your fridge
            </Meta>
          )}
        </dl>
        {data.tags.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-1.5 print:hidden">
            {data.tags.map((t) => (
              <Pill key={t}>{t}</Pill>
            ))}
          </div>
        )}
      </header>

      <div className="grid gap-8 p-6 sm:p-8 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] print:block print:px-0">
        <section aria-labelledby="ingredients-title">
          <h3 id="ingredients-title" className="text-lg font-bold text-ink">
            Ingredients
          </h3>
          <ul className="mt-3 space-y-2">
            {data.ingredients.map((ing, i) => (
              <li key={i} className="flex gap-2.5 text-[15px] leading-snug">
                {ing.have ? (
                  <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-leaf text-white print:border print:border-ink print:bg-white print:text-ink">
                    <CheckIcon width={13} height={13} strokeWidth={3} />
                    <span className="sr-only">In your fridge:</span>
                  </span>
                ) : (
                  <span className="mt-0.5 size-5 shrink-0 rounded-full border-2 border-line" aria-hidden />
                )}
                <span className={ing.have ? "font-semibold text-leaf-dark print:text-ink" : ""}>{ing.text}</span>
              </li>
            ))}
          </ul>
          {have > 0 && <p className="mt-3 text-xs text-muted print:hidden">Ticked items are already in your fridge.</p>}
        </section>

        <section aria-labelledby="steps-title" className="print:mt-6">
          <h3 id="steps-title" className="text-lg font-bold text-ink">
            Method
          </h3>
          {data.steps.length ? (
            <ol className="mt-3 space-y-4">
              {data.steps.map((step, i) => (
                <li key={i} className="flex gap-3">
                  <span className="grid size-7 shrink-0 place-items-center rounded-full bg-leaf-tint text-sm font-bold text-leaf-dark tabular-nums print:bg-white print:ring-1 print:ring-ink">
                    {i + 1}
                  </span>
                  <p className="pt-0.5 leading-relaxed">{step}</p>
                </li>
              ))}
            </ol>
          ) : (
            <p className="mt-3 text-muted">No steps were recorded for this recipe.</p>
          )}
        </section>
      </div>

      <footer className="border-t border-line px-6 py-4 text-xs text-muted sm:px-8 print:px-0">
        Recipe from{" "}
        <a href={foodComUrl(data)} target="_blank" rel="noopener noreferrer" className="underline underline-offset-2 hover:text-leaf-dark">
          Food.com
        </a>
        {data.serving_size && <> · Serving size {data.serving_size}</>}
      </footer>
    </article>
  );
}

function Meta({ icon, label, children }: { icon: React.ReactNode; label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 text-ink">
      <span className="text-leaf">{icon}</span>
      <dt className="sr-only">{label}</dt>
      <dd className="font-medium">{children}</dd>
    </div>
  );
}
