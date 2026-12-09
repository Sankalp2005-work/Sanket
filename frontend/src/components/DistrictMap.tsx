import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useRef } from "react";
import type { DistrictHeatmapItem, HeatmapResponse } from "@/lib/api";
import { displayDistrict } from "@/lib/districts";

export interface DistrictFeatureSelection {
  name: string;
  lgdCode: string;
  item: DistrictHeatmapItem | null;
}

export interface DistrictMapProps {
  data: HeatmapResponse;
  selectedDistrictName?: string | null;
  onSelectDistrict?: (district: DistrictHeatmapItem) => void;
  onSelectFeature?: (selection: DistrictFeatureSelection) => void;
}

function readToken(name: string, fallback: string): string {
  if (typeof window === "undefined") return fallback;
  const val = getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim();
  return val || fallback;
}

function lerpHex(hexA: string, hexB: string, t: number): string {
  const clamped = Math.max(0, Math.min(1, t));
  const parse = (h: string) => {
    const clean = h.replace("#", "");
    return [
      parseInt(clean.slice(0, 2), 16),
      parseInt(clean.slice(2, 4), 16),
      parseInt(clean.slice(4, 6), 16),
    ];
  };
  const [r1, g1, b1] = parse(hexA);
  const [r2, g2, b2] = parse(hexB);
  const r = Math.round(r1 + (r2 - r1) * clamped);
  const g = Math.round(g1 + (g2 - g1) * clamped);
  const b = Math.round(b1 + (b2 - b1) * clamped);
  return `#${[r, g, b].map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

/**
 * Continuous choropleth ramp from warm neutral grey (0 / low complaints)
 * through saffron to deep terracotta (high complaints), the site palette.
 */
export function getGreyToCherryColor(count: number, maxCount: number): string {
  if (count <= 0 || maxCount <= 0) {
    return "#E3E7DA";
  }
  const ratio = Math.max(0, Math.min(1, count / maxCount));
  const stops: Array<[number, string]> = [
    [0.0, "#EADFC4"],
    [0.35, "#F0B477"],
    [0.68, "#C9602D"],
    [1.0, "#7A2E12"],
  ];
  for (let i = 0; i < stops.length - 1; i++) {
    const [t0, c0] = stops[i];
    const [t1, c1] = stops[i + 1];
    if (ratio >= t0 && ratio <= t1) {
      const localT = (ratio - t0) / Math.max(0.0001, t1 - t0);
      return lerpHex(c0, c1, localT);
    }
  }
  return "#7A2E12";
}

export function DistrictMap({
  data,
  selectedDistrictName,
  onSelectDistrict,
  onSelectFeature,
}: DistrictMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const geoLayerRef = useRef<L.GeoJSON | null>(null);
  const selectedNameRef = useRef<string | null | undefined>(selectedDistrictName);
  const onSelectDistrictRef = useRef(onSelectDistrict);
  const onSelectFeatureRef = useRef(onSelectFeature);

  selectedNameRef.current = selectedDistrictName;
  onSelectDistrictRef.current = onSelectDistrict;
  onSelectFeatureRef.current = onSelectFeature;

  // Initialize Leaflet map instance once on mount
  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    const leafletEl = container as HTMLDivElement & { _leaflet_id?: number };
    if (leafletEl._leaflet_id) {
      delete leafletEl._leaflet_id;
    }

    const mapInstance = L.map(container, {
      center: [26.85, 80.5],
      zoom: 6,
      zoomControl: true,
      attributionControl: false,
    });
    mapRef.current = mapInstance;

    return () => {
      geoLayerRef.current = null;
      mapInstance.remove();
      mapRef.current = null;
      if (leafletEl._leaflet_id) {
        delete leafletEl._leaflet_id;
      }
    };
  }, []);

  // Rebuild GeoJSON layer only when heatmap data changes
  useEffect(() => {
    const mapInstance = mapRef.current;
    if (!mapInstance) return;

    if (geoLayerRef.current) {
      geoLayerRef.current.remove();
      geoLayerRef.current = null;
    }

    const maxCount = Math.max(1, ...data.districts.map((d) => d.total_count));
    const borderColor = readToken("--border-strong", "#9c9488");
    const activeBorder = readToken("--accent-primary", "#ad461f");
    const hoverBorder = readToken("--text-primary", "#171415");

    const byName = new Map<string, DistrictHeatmapItem>(
      data.districts.map((d) => [d.district_name.toLowerCase(), d])
    );

    const styleFeature = (feature?: GeoJSON.Feature): L.PathOptions => {
      const rawName = String(feature?.properties?.name ?? "").toLowerCase();
      const item = byName.get(rawName);
      const count = item?.total_count ?? 0;
      const fillColor = getGreyToCherryColor(count, maxCount);
      const isSelected =
        Boolean(selectedNameRef.current) &&
        rawName === selectedNameRef.current?.toLowerCase();

      return {
        color: isSelected ? activeBorder : borderColor,
        weight: isSelected ? 2.6 : 1,
        fillColor,
        fillOpacity: isSelected ? 0.96 : 0.88,
      };
    };

    const geoLayer = L.geoJSON(
      data.geojson as unknown as GeoJSON.GeoJsonObject,
      {
        style: styleFeature,
        onEachFeature: (feature, layer) => {
          const name = String(feature?.properties?.name ?? "District");
          const label = displayDistrict(name);
          const lgdCode = String(feature?.properties?.lgd_code ?? "");
          const item = byName.get(name.toLowerCase()) ?? null;

          const tooltipHtml = item
            ? `<strong>${label}</strong><br/>Live Issues: <b>${item.total_count}</b><br/>High Urgency (U4-5): ${item.high_urgency_count}<br/>Human Review: ${item.abstained_count}`
            : `<strong>${label}</strong><br/>Live Issues: <b>0</b><br/><span style="opacity:0.75">Click to view district details</span>`;

          layer.bindTooltip(tooltipHtml, { sticky: true });

          layer.on("mouseover", () => {
            if ("setStyle" in layer && typeof layer.setStyle === "function") {
              layer.setStyle({ weight: 2.2, color: hoverBorder, fillOpacity: 0.96 });
            }
          });

          layer.on("mouseout", () => {
            geoLayer.resetStyle(layer);
          });

          layer.on("click", () => {
            onSelectFeatureRef.current?.({ name, lgdCode, item });
            if (item) {
              onSelectDistrictRef.current?.(item);
            }
          });
        },
      }
    ).addTo(mapInstance);

    geoLayerRef.current = geoLayer;

    const fitFullState = () => {
      mapInstance.invalidateSize();
      const bounds = geoLayer.getBounds();
      if (bounds.isValid()) {
        mapInstance.fitBounds(bounds, { padding: [14, 14] });
      }
    };

    fitFullState();
    const resizeTimer = window.setTimeout(fitFullState, 180);

    return () => {
      window.clearTimeout(resizeTimer);
    };
  }, [data]);

  // Update selection styling in-place without recreating map or resetting zoom
  useEffect(() => {
    const geoLayer = geoLayerRef.current;
    if (!geoLayer) return;
    geoLayer.resetStyle();
  }, [selectedDistrictName]);

  return (
    <div style={{ display: "grid", gap: 10 }}>
      <div
        ref={containerRef}
        aria-label="Uttar Pradesh 75-District Live Grievance Heatmap"
        style={{
          height: 460,
          width: "100%",
          borderRadius: "var(--radius-sm)",
          border: "1px solid var(--border-subtle)",
          backgroundColor: "var(--bg-canvas)",
          overflow: "hidden",
        }}
      />
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          gap: 14,
          flexWrap: "wrap",
          fontSize: "0.75rem",
          color: "var(--text-muted)",
        }}
      >
        <span>
          75-District Uttar Pradesh GeoJSON • Click any district to inspect live issues
        </span>
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
          }}
        >
          <span>Low / 0</span>
          <span
            aria-hidden="true"
            style={{
              width: 112,
              height: 10,
              borderRadius: "var(--radius-pill)",
              border: "1px solid var(--border-subtle)",
              background:
                "linear-gradient(90deg, #E3E7DA 0%, #F0B477 40%, #C9602D 72%, #7A2E12 100%)",
            }}
          />
          <span style={{ color: "var(--accent-primary)", fontWeight: 700 }}>
            High Complaints
          </span>
        </div>
      </div>
    </div>
  );
}
