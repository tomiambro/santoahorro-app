export type RadiusOption = 1000 | 2500 | 5000 | 10000;

export const RADIUS_OPTIONS: ReadonlyArray<{ value: RadiusOption; label: string }> = [
  { value: 1000, label: "1 km" },
  { value: 2500, label: "2,5 km" },
  { value: 5000, label: "5 km" },
  { value: 10000, label: "10 km" },
];

export interface StoredLocation {
  mode: "barrio" | "gps";
  barrioSlug: string | null;
  label: string;
  zonaAmba: string | null;
  lat: number;
  lng: number;
  radiusM: RadiusOption;
}

export const LOCATION_STORAGE_KEY = "santoahorro:location:v1";

export const DEFAULT_LOCATION: StoredLocation = {
  mode: "barrio",
  barrioSlug: "palermo",
  label: "Palermo",
  zonaAmba: "caba",
  lat: -34.5889,
  lng: -58.4106,
  radiusM: 2500,
};

function isValidRadius(value: unknown): value is RadiusOption {
  return value === 1000 || value === 2500 || value === 5000 || value === 10000;
}

export function readStoredLocation(): StoredLocation {
  if (typeof window === "undefined") return DEFAULT_LOCATION;
  try {
    const raw = window.localStorage.getItem(LOCATION_STORAGE_KEY);
    if (!raw) return DEFAULT_LOCATION;
    const parsed = JSON.parse(raw) as Partial<StoredLocation>;
    if (
      typeof parsed.lat !== "number" ||
      typeof parsed.lng !== "number" ||
      !Number.isFinite(parsed.lat) ||
      !Number.isFinite(parsed.lng) ||
      parsed.lat < -90 ||
      parsed.lat > 90 ||
      parsed.lng < -180 ||
      parsed.lng > 180 ||
      typeof parsed.label !== "string" ||
      !parsed.label.trim()
    ) {
      return DEFAULT_LOCATION;
    }
    return {
      mode: parsed.mode === "gps" ? "gps" : "barrio",
      barrioSlug: typeof parsed.barrioSlug === "string" ? parsed.barrioSlug : null,
      label: parsed.label.trim(),
      zonaAmba: typeof parsed.zonaAmba === "string" ? parsed.zonaAmba : null,
      lat: parsed.lat,
      lng: parsed.lng,
      radiusM: isValidRadius(parsed.radiusM) ? parsed.radiusM : 2500,
    };
  } catch {
    return DEFAULT_LOCATION;
  }
}

export function saveStoredLocation(location: StoredLocation): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(LOCATION_STORAGE_KEY, JSON.stringify(location));
  } catch {
    // Ignore storage access errors.
  }
}

export function requestBrowserLocation(radiusM: RadiusOption): Promise<StoredLocation> {
  return new Promise((resolve, reject) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      reject(new Error("Tu navegador no soporta geolocalización. Elegí tu barrio en la lista."));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        resolve({
          mode: "gps",
          barrioSlug: null,
          label: "Tu ubicación",
          zonaAmba: null,
          lat: Number(position.coords.latitude.toFixed(6)),
          lng: Number(position.coords.longitude.toFixed(6)),
          radiusM,
        });
      },
      (error) => {
        if (error.code === error.PERMISSION_DENIED) {
          reject(new Error("Permiso denegado. Podés elegir tu barrio o partido en AMBA."));
        } else if (error.code === error.TIMEOUT) {
          reject(new Error("Tiempo de espera agotado al obtener tu ubicación."));
        } else {
          reject(new Error("Ubicación no disponible en este momento. Elegí tu barrio."));
        }
      },
      {
        enableHighAccuracy: false,
        timeout: 8000,
        maximumAge: 180_000,
      },
    );
  });
}
