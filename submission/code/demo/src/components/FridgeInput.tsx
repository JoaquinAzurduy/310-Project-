import { useEffect, useId, useRef, useState } from "react";
import { getJSON } from "../api";

type Suggestion = { name: string; recipes: number };

type Props = {
  items: string[];
  onChange: (items: string[]) => void;
  max: number;
};

/** Ingredient chips plus an autocomplete box backed by the recipe vocabulary. */
export function FridgeInput({ items, onChange, max }: Props) {
  const [text, setText] = useState("");
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);
  const listId = useId();
  const full = items.length >= max;

  useEffect(() => {
    const q = text.trim();
    if (!q) {
      setSuggestions([]);
      return;
    }
    const ctrl = new AbortController();
    const t = setTimeout(() => {
      getJSON<Suggestion[]>(`/api/ingredients?q=${encodeURIComponent(q)}&limit=8`, ctrl.signal)
        .then((s) => {
          setSuggestions(s.filter((x) => !items.includes(x.name)));
          setActive(0);
        })
        .catch(() => {});
    }, 120);
    return () => {
      clearTimeout(t);
      ctrl.abort();
    };
  }, [text, items]);

  const add = (name: string) => {
    const v = name.trim().toLowerCase();
    if (!v || items.includes(v) || full) return;
    onChange([...items, v]);
    setText("");
    setOpen(false);
  };

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(a + 1, suggestions.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      add(open && suggestions[active] ? suggestions[active].name : text);
    } else if (e.key === "Escape") {
      setOpen(false);
    } else if (e.key === "Backspace" && !text && items.length) {
      onChange(items.slice(0, -1));
    }
  };

  const showList = open && suggestions.length > 0;

  return (
    <div className="relative">
      <div
        className="flex min-h-14 flex-wrap items-center gap-2 rounded-xl border border-line bg-white px-3 py-2 shadow-sm focus-within:border-leaf focus-within:ring-2 focus-within:ring-leaf/25"
        onClick={() => inputRef.current?.focus()}
      >
        {items.map((it) => (
          <span key={it} className="inline-flex items-center gap-1 rounded-full bg-tomato py-1 pr-1 pl-3 text-sm font-semibold text-white">
            {it}
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onChange(items.filter((x) => x !== it));
              }}
              className="grid size-6 place-items-center rounded-full hover:bg-white/20 focus-visible:outline-2 focus-visible:outline-white"
              aria-label={`Remove ${it}`}
            >
              ×
            </button>
          </span>
        ))}
        <input
          ref={inputRef}
          value={text}
          disabled={full}
          onChange={(e) => {
            setText(e.target.value);
            setOpen(true);
          }}
          onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 120)}
          onKeyDown={onKeyDown}
          placeholder={full ? `Fridge full (${max} items)` : items.length ? "Add another ingredient" : "Type an ingredient, e.g. egg"}
          className="min-w-48 flex-1 bg-transparent py-1 text-base outline-none placeholder:text-muted disabled:cursor-not-allowed"
          role="combobox"
          aria-label="Ingredients in your fridge"
          aria-expanded={showList}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-activedescendant={showList ? `${listId}-${active}` : undefined}
        />
      </div>
      {showList && (
        <ul id={listId} role="listbox" className="absolute z-20 mt-1 w-full overflow-hidden rounded-xl border border-line bg-white py-1 shadow-lg">
          {suggestions.map((s, i) => (
            <li
              key={s.name}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(e) => {
                e.preventDefault();
                add(s.name);
              }}
              onMouseEnter={() => setActive(i)}
              className={`flex cursor-pointer justify-between px-4 py-2 text-sm ${i === active ? "bg-leaf-tint" : ""}`}
            >
              <span className="font-medium">{s.name}</span>
              <span className="text-muted">{s.recipes.toLocaleString("en-US")} recipes</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
