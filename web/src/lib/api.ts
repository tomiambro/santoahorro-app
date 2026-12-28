export interface ApiHealth {
  status: "ok" | "degraded";
  db: "ok" | "error";
  postgis: string | null;
  cache: "ok" | "error";
}

export async function fetchApiHealth(signal?: AbortSignal): Promise<ApiHealth> {
  const response = await fetch("/api/health", {
    method: "GET",
    credentials: "include",
    headers: { Accept: "application/json" },
    signal,
  });

  if (!response.ok) {
    throw new Error(`API healthcheck failed with status ${response.status}`);
  }

  return (await response.json()) as ApiHealth;
}
