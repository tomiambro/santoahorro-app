import { ShieldCheck, Users } from "lucide-react";

interface ProvenanceBadgeProps {
  source: string;
  compact?: boolean;
}

export function ProvenanceBadge({ source, compact = false }: ProvenanceBadgeProps) {
  const isOficial = source === "oficial";

  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1 rounded-md border font-medium leading-none ${
        compact ? "px-1.5 py-1 text-[11px]" : "px-2 py-1 text-xs"
      }`}
      style={{
        backgroundColor: isOficial ? "var(--prov-oficial-bg)" : "var(--prov-vecinos-bg)",
        color: isOficial ? "var(--prov-oficial-text)" : "var(--prov-vecinos-text)",
        borderColor: isOficial ? "var(--prov-oficial-border)" : "var(--prov-vecinos-border)",
      }}
    >
      {isOficial ? (
        <ShieldCheck className="h-3 w-3 shrink-0" aria-hidden="true" />
      ) : (
        <Users className="h-3 w-3 shrink-0" aria-hidden="true" />
      )}
      <span>{isOficial ? "Oficial" : "Vecinos"}</span>
    </span>
  );
}
