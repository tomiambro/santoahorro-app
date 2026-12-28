import { useEffect, useState } from "react";
import { ListChecks, MapPin, Percent, Sparkles } from "lucide-react";

import { fetchApiHealth, type ApiHealth } from "./lib/api";

type TabId = "hoy" | "mapa" | "lista";

interface PaymentToken {
  label: string;
  color: string;
}

const PAYMENT_TOKENS: PaymentToken[] = [
  { label: "MODO", color: "var(--pm-modo)" },
  { label: "Mercado Pago", color: "var(--pm-mercado-pago)" },
  { label: "Cuenta DNI", color: "var(--pm-cuenta-dni)" },
  { label: "Efectivo", color: "var(--pm-efectivo)" },
];

const NAV_ITEMS: Array<{ id: TabId; label: string; icon: typeof Percent }> = [
  { id: "hoy", label: "Hoy", icon: Percent },
  { id: "mapa", label: "Mapa", icon: MapPin },
  { id: "lista", label: "Lista", icon: ListChecks },
];

type HealthState =
  | { status: "checking" }
  | { status: "online"; data: ApiHealth }
  | { status: "offline" };

export default function App() {
  const [activeTab, setActiveTab] = useState<TabId>("hoy");
  const [health, setHealth] = useState<HealthState>({ status: "checking" });

  useEffect(() => {
    const controller = new AbortController();
    fetchApiHealth(controller.signal)
      .then((data) => {
        setHealth({ status: "online", data });
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setHealth({ status: "offline" });
        }
      });

    return () => {
      controller.abort();
    };
  }, []);

  const healthLabel =
    health.status === "online"
      ? "API conectada"
      : health.status === "checking"
        ? "Verificando API"
        : "Modo vista previa";

  const healthDotColor =
    health.status === "online"
      ? "var(--pm-modo)"
      : health.status === "checking"
        ? "var(--pm-efectivo)"
        : "var(--text-secondary)";

  return (
    <div className="min-h-[100dvh] flex flex-col bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      <header className="sticky top-0 z-10 border-b border-[var(--border-subtle)] bg-[var(--bg-canvas)]/90 backdrop-blur-md">
        <div className="mx-auto w-full max-w-2xl px-4 py-3 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 min-w-0">
            <img src="/favicon.svg" alt="" width={28} height={28} className="shrink-0 rounded-lg" />
            <div className="min-w-0">
              <p className="m-0 text-sm font-semibold tracking-tight leading-tight truncate">
                santoahorro.ar
              </p>
              <p className="m-0 text-xs text-[var(--text-secondary)] leading-tight truncate">
                AMBA · CABA y GBA
              </p>
            </div>
          </div>

          <span
            data-testid="api-health-pill"
            className="inline-flex shrink-0 items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 py-1 text-xs font-medium text-[var(--text-secondary)]"
          >
            <span
              className="h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: healthDotColor }}
              aria-hidden="true"
            />
            {healthLabel}
          </span>
        </div>
      </header>

      <main className="flex-1 mx-auto w-full max-w-2xl px-4 pt-5 pb-24 flex flex-col gap-5">
        {activeTab === "hoy" && (
          <section aria-labelledby="hoy-heading" className="flex flex-col gap-5">
            <div className="flex flex-col gap-1">
              <h1 id="hoy-heading" className="m-0 text-2xl font-semibold tracking-tight">
                Mejores descuentos hoy
              </h1>
              <p className="m-0 text-sm text-[var(--text-secondary)]">
                Ordenados por porcentaje según tus medios de pago en AMBA.
              </p>
            </div>

            <div className="flex flex-wrap gap-2" aria-label="Medios de pago">
              {PAYMENT_TOKENS.map((pm) => (
                <span
                  key={pm.label}
                  className="inline-flex items-center gap-1.5 rounded-full border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)]"
                >
                  <span
                    className="h-2 w-2 rounded-full shrink-0"
                    style={{ backgroundColor: pm.color }}
                    aria-hidden="true"
                  />
                  {pm.label}
                </span>
              ))}
            </div>

            <article className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 flex flex-col gap-3">
              <div className="flex items-start justify-between gap-3">
                <div className="flex flex-col gap-1">
                  <span className="inline-flex w-fit items-center gap-1 text-[11px] font-medium uppercase tracking-wider text-[var(--text-secondary)]">
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                    Base de Fase 1 lista
                  </span>
                  <h2 className="m-0 text-base font-semibold">Tu feed diario arranca acá</h2>
                </div>
                <span className="tabular-nums rounded-lg bg-[var(--bg-elevated)] px-2.5 py-1 text-sm font-semibold text-[var(--pm-modo)]">
                  0% →
                </span>
              </div>
              <p className="m-0 text-sm text-[var(--text-secondary)] leading-relaxed">
                En los próximos tickets se conectan los modelos PostGIS, los scrapers de ofertas
                Oficial y las cargas de Vecinos para completar el ranking, el mejor comercio por
                rubro y dónde comprar en un solo lugar.
              </p>
            </article>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <article className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 flex flex-col gap-1.5">
                <h2 className="m-0 text-sm font-semibold">Comprá por categoría</h2>
                <p className="m-0 text-xs text-[var(--text-secondary)] leading-relaxed">
                  8 rubros clave: carnes, verdulería, almacén, lácteos, panadería, dietética,
                  limpieza y farmacia.
                </p>
              </article>
              <article className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-4 flex flex-col gap-1.5">
                <h2 className="m-0 text-sm font-semibold">Comprá en un solo lugar</h2>
                <p className="m-0 text-xs text-[var(--text-secondary)] leading-relaxed">
                  Recomendación directa del mejor supermercado, chino o almacén para toda la
                  compra.
                </p>
              </article>
            </div>
          </section>
        )}

        {activeTab === "mapa" && (
          <section aria-labelledby="mapa-heading" className="flex flex-col gap-4">
            <div className="flex flex-col gap-1">
              <h1 id="mapa-heading" className="m-0 text-2xl font-semibold tracking-tight">
                Mapa de descuentos
              </h1>
              <p className="m-0 text-sm text-[var(--text-secondary)]">
                Explorá comercios cercanos en CABA y Gran Buenos Aires.
              </p>
            </div>

            <article className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 text-center flex flex-col items-center gap-2.5">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[var(--bg-elevated)] text-[var(--text-secondary)]">
                <MapPin className="h-5 w-5" aria-hidden="true" />
              </span>
              <h2 className="m-0 text-base font-semibold">Mapa vectorial en preparación</h2>
              <p className="m-0 max-w-sm text-sm text-[var(--text-secondary)] leading-relaxed">
                Próximamente vas a ver pins agrupados por medio de pago con acceso directo a
                &ldquo;Cómo llegar&rdquo;.
              </p>
            </article>
          </section>
        )}

        {activeTab === "lista" && (
          <section aria-labelledby="lista-heading" className="flex flex-col gap-4">
            <div className="flex flex-col gap-1">
              <h1 id="lista-heading" className="m-0 text-2xl font-semibold tracking-tight">
                Lista de compras
              </h1>
              <p className="m-0 text-sm text-[var(--text-secondary)]">
                Escribí lo que necesitás y lo etiquetamos por categoría sin conexión.
              </p>
            </div>

            <article className="rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-6 text-center flex flex-col items-center gap-2.5">
              <span className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-[var(--bg-elevated)] text-[var(--text-secondary)]">
                <ListChecks className="h-5 w-5" aria-hidden="true" />
              </span>
              <h2 className="m-0 text-base font-semibold">Auto-etiquetado en preparación</h2>
              <p className="m-0 max-w-sm text-sm text-[var(--text-secondary)] leading-relaxed">
                Tu lista offline se guarda en el dispositivo y resalta automáticamente los rubros
                en la pestaña Hoy.
              </p>
            </article>
          </section>
        )}
      </main>

      <nav
        aria-label="Navegación principal"
        className="fixed bottom-0 inset-x-0 z-10 border-t border-[var(--border-subtle)] bg-[var(--bg-surface)]/95 backdrop-blur-md pb-[env(safe-area-inset-bottom)]"
      >
        <div className="mx-auto w-full max-w-2xl grid grid-cols-3">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => {
            const isActive = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                onClick={() => setActiveTab(id)}
                aria-current={isActive ? "page" : undefined}
                className="min-h-[56px] min-w-[44px] flex flex-col items-center justify-center gap-1 border-0 bg-transparent text-xs font-medium cursor-pointer transition-colors"
                style={{ color: isActive ? "var(--text-primary)" : "var(--text-secondary)" }}
              >
                <Icon className="h-5 w-5" aria-hidden="true" />
                <span>{label}</span>
              </button>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
