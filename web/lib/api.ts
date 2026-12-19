const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Location = {
  location_id: string; district_id: string; level: "district" | "ds"; name_en: string; name_si: string | null; name_ta: string | null; is_pilot: boolean;
  lat: number | null; lon: number | null;
};
export type ForecastDay = { date: string; rain_mm: number | null; rain_prob_pct: number | null; tmax_c: number | null; tmin_c: number | null };
export type Forecast =
  | { available: true; days: ForecastDay[]; hints: { code: string; date: string; value: number }[]; as_of: string; source: { url: string } }
  | { available: false; message_code: string };
export type CropRow = {
  crop_id: string; name_en: string; name_si: string; name_ta: string; level: string; reasons: string[];
  sowing_status: string | null;
};
export type CropsResponse = { season_type: "MAHA" | "YALA"; as_of: string; crops: CropRow[] };
export type Fertilizer =
  | { available: true; rows: Record<string, string>[]; sources: string[] }
  | { available: false; message_code: string };

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`);
  if (!r.ok) throw new Error(`${r.status} ${path}`);
  return r.json() as Promise<T>;
}

export const api = {
  districts: () => get<Location[]>("/v1/districts"),
  divisions: (districtId: string) => get<Location[]>(`/v1/locations?district_id=${encodeURIComponent(districtId)}`),
  forecast: (id: string) => get<Forecast>(`/v1/weather/${id}/forecast`),
  crops: (id: string) => get<CropsResponse>(`/v1/locations/${id}/crops`),
  fertilizer: (cropId: string, locationId: string) =>
    get<Fertilizer>(`/v1/fertilizer?crop_id=${cropId}&location_id=${locationId}`),
};
