type AnalyticsEventName =
  | "hoy_loaded"
  | "show_all_clicked"
  | "map_tab_opened"
  | "filter_toggled"
  | "store_sheet_opened";

type EventProperties = Record<string, string | number | boolean | null | undefined>;

interface PostHogLike {
  capture: (event: string, properties?: Record<string, unknown>) => void;
}

let initPromise: Promise<PostHogLike | null> | null = null;

function getPostHogInstance(): Promise<PostHogLike | null> {
  const apiKey = import.meta.env.VITE_POSTHOG_KEY?.trim();
  if (!apiKey || typeof window === "undefined") {
    return Promise.resolve(null);
  }
  if (!initPromise) {
    initPromise = import("posthog-js")
      .then((module) => {
        const client = module.default;
        client.init(apiKey, {
          api_host: import.meta.env.VITE_POSTHOG_HOST?.trim() || "https://us.i.posthog.com",
          autocapture: false,
          capture_pageview: false,
          persistence: "memory",
          person_profiles: "never",
          disable_session_recording: true,
        });
        return client;
      })
      .catch(() => null);
  }
  return initPromise;
}

export function trackEvent(event: AnalyticsEventName, properties?: EventProperties): void {
  const apiKey = import.meta.env.VITE_POSTHOG_KEY?.trim();
  if (!apiKey) return;
  void getPostHogInstance().then((client) => {
    if (!client) return;
    try {
      client.capture(event, properties);
    } catch {
      // Never break user interactions on telemetry errors.
    }
  });
}
