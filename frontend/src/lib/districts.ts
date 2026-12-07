/**
 * The district boundary GeoJSON, and therefore the database, still uses names from
 * before the 2018 renames. People read the current official names, so every label
 * shown on screen goes through `displayDistrict`. Lookups and keys keep the stored name.
 * Mirrors CURRENT_NAMES in backend/app/services/geo_gazetteer.py.
 */
const CURRENT_NAMES: Record<string, string> = {
  Allahabad: "Prayagraj",
  Faizabad: "Ayodhya",
  "Mahamaya Nagar": "Hathras",
  "Sant Ravi Das Nagar(bhadohi)": "Bhadohi",
};

export function displayDistrict(name: string): string;
export function displayDistrict(name: string | null | undefined): string | null | undefined;
export function displayDistrict(name: string | null | undefined): string | null | undefined {
  if (!name) return name;
  return CURRENT_NAMES[name] ?? name;
}
