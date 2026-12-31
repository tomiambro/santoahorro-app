import { ListChecks, Percent } from "lucide-react";

import { readShoppingListItems } from "../../lib/shoppingListStorage";

interface ListaTabProps {
  onGoToHoy: () => void;
}

export function ListaTab({ onGoToHoy }: ListaTabProps) {
  const items = readShoppingListItems();
  const uncheckedCount = items.filter((item) => !item.checked).length;

  return (
    <section aria-labelledby="lista-heading" className="flex flex-col gap-5">
      <div className="flex flex-col gap-1">
        <h1
          id="lista-heading"
          className="m-0 text-xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-2xl"
        >
          Lista de compras
        </h1>
        <p className="m-0 text-xs text-[var(--text-secondary)] sm:text-sm">
          Escribí lo que necesitás y lo etiquetamos por categoría sin conexión.
        </p>
      </div>

      {items.length > 0 && (
        <article className="flex flex-col gap-2.5 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="m-0 text-sm font-semibold text-[var(--text-primary)]">
              Guardada en este dispositivo
            </h2>
            <span className="tabular-nums text-xs text-[var(--text-secondary)]">
              {uncheckedCount} pendientes
            </span>
          </div>
          <ul className="m-0 flex list-none flex-col gap-1.5 p-0">
            {items.map((item) => (
              <li
                key={item.id}
                className="flex items-center justify-between gap-2 rounded-xl bg-[var(--bg-canvas)] px-3 py-2 text-sm"
              >
                <span
                  className={
                    item.checked
                      ? "text-[var(--text-secondary)] line-through"
                      : "text-[var(--text-primary)]"
                  }
                >
                  {item.text}
                </span>
                {item.category && (
                  <span className="rounded-full border border-[var(--highlight-border)] bg-[var(--highlight-bg)] px-2 py-0.5 text-[11px] font-medium text-[var(--highlight-accent)]">
                    {item.category.replace("_", " ")}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </article>
      )}

      <article className="flex flex-col items-center gap-3 rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-5 py-8 text-center">
        <span className="inline-flex h-11 w-11 items-center justify-center rounded-full bg-[var(--bg-elevated)] text-[var(--highlight-accent)]">
          <ListChecks className="h-5 w-5" aria-hidden="true" />
        </span>
        <h2 className="m-0 text-base font-semibold text-[var(--text-primary)]">
          Auto-etiquetado inteligente en camino
        </h2>
        <p className="m-0 max-w-sm text-sm leading-relaxed text-[var(--text-secondary)]">
          En el próximo ticket vas a poder cargar productos offline con sugerencia automática de
          rubro y resaltado directo en la pestaña Hoy.
        </p>
        <button
          type="button"
          onClick={onGoToHoy}
          className="mt-1 inline-flex min-h-[44px] items-center gap-2 rounded-xl bg-[var(--text-primary)] px-4 text-sm font-semibold text-[var(--bg-canvas)] transition-opacity hover:opacity-90"
        >
          <Percent className="h-4 w-4" aria-hidden="true" />
          Volver a Hoy
        </button>
      </article>
    </section>
  );
}
