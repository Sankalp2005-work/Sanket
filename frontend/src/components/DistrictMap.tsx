import "leaflet/dist/leaflet.css";
import L from "leaflet";
import { useEffect, useRef } from "react";
import type { DistrictHeatmapItem, HeatmapResponse } from "@/lib/api";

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

function pickDensityToken(count: number, maxCount: number): string {
  if (count === 0) return "--bg-surface";
  const ratio = maxCount > 0 ? count / maxCount : 0;
  if (ratio >= 0.75) return "--accent-primary";
  if (ratio >= 0.5) return "--accent-primary-bright";
  if (ratio >= 0.25) return "--urgency-4";
  return "--urgency-3";
}

export function DistrictMap({
  data,
  selectedDistrictName,
  onSelectDistrict,
  onSelectFeature,
}: DistrictMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const onSelectDistrictRef = useRef(onSelectDistrict);
  const onSelectFeatureRef = useRef(onSelectFeature);
  onSelectDistrictRef.current = onSelectDistrict;
  onSelectFeatureRef.current = onSelectFeature;

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return;

    // Clean any stale Leaflet id before initializing (handles React 19 StrictMode cleanly)
    const leafletEl = container as HTMLDivElement & { _leaflet_id?: number };
    if (leafletEl._leaflet_id) {
      delete leafletEl._leaflet_id;
    }

    const maxCount = Math.max(1, ...data.districts.map((d) => d.total_count));
    const borderColor = readToken("--border-strong", "#888");
    const activeBorder = readToken("--accent-primary", "#6e0d25");
    const hoverBorder = readToken("--text-primary", "#171415");

    const mapInstance = L.map(container, {
      center: [26.85, 80.5],
      zoom: 6,
      zoomControl: true,
      attributionControl: false,
    });
    mapRef.current = mapInstance;

    const byName = new Map<string, DistrictHeatmapItem>(
      data.districts.map((d) => [d.district_name.toLowerCase(), d])
    );

    // Full 75-district Uttar Pradesh offline GeoJSON choropleth layer
    const geoLayer = L.geoJSON(
      data.geojson as unknown as GeoJSON.GeoJsonObject,
      {
        style: (feature) => {
          const rawName = String(feature?.properties?.name ?? "").toLowerCase();
          const item = byName.get(rawName);
          const count = item?.total_count ?? 0;
          const fillColor = readToken(
            pickDensityToken(count, maxCount),
            "#f4f2ec"
          );
          const isSelected =
            Boolean(selectedDistrictName) &&
            rawName === selectedDistrictName?.toLowerCase();

          return {
            color: isSelected ? activeBorder : borderColor,
            weight: isSelected ? 2.8 : 1,
            fillColor,
            fillOpacity: isSelected
              ? count > 0
                ? 0.85
                : 0.48
              : count > 0
                ? 0.72
                : 0.55,
          };
        },
        onEachFeature: (feature, layer) => {
          const name = String(feature?.properties?.name ?? "District");
          const lgdCode = String(feature?.properties?.lgd_code ?? "");
          const item = byName.get(name.toLowerCase()) ?? null;

          const tooltipHtml = item
            ? `<strong>${name}</strong><br/>Live Issues: <b>${item.total_count}</b><br/>High Urgency (U4-5): ${item.high_urgency_count}<br/>Human Review: ${item.abstained_count}`
            : `<strong>${name}</strong><br/>Live Issues: <b>0</b><br/><span style="opacity:0.75">Click to view district details</span>`;

          layer.bindTooltip(tooltipHtml, { sticky: true });

          layer.on("mouseover", () => {
            if ("setStyle" in layer && typeof layer.setStyle === "function") {
              layer.setStyle({ weight: 2.2, color: hoverBorder });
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

    // Live hotspot markers for districts with active complaints
    data.districts.forEach((d) => {
      if (d.total_count <= 0) return;
      const radius = Math.max(7, Math.min(22, 7 + Math.sqrt(d.total_count) * 0.9));
      const marker = L.circleMarker([d.centroid[0], d.centroid[1]], {
        radius,
        color: readToken("--accent-primary-contrast", "#faf7f2"),
        weight: 1.5,
        fillColor: activeBorder,
        fillOpacity: 0.88,
      });
      marker.bindTooltip(
        `<strong>${d.district_name}</strong>: ${d.total_count} live issues`,
        { direction: "top" }
      );
      marker.on("click", () => {
        onSelectFeatureRef.current?.({
          name: d.district_name,
          lgdCode: d.lgd_code,
          item: d,
        });
        onSelectDistrictRef.current?.(d);
      });
      marker.addTo(mapInstance);
    });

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
      mapInstance.remove();
      mapRef.current = null;
      if (leafletEl._leaflet_id) {
        delete leafletEl._leaflet_id;
      }
    };
  }, [data, selectedDistrictName]);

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
          gap: 14,
          flexWrap: "wrap",
          fontSize: "0.75rem",
          color: "var(--text-muted)",
        }}
      >
        <span>
          75-District Uttar Pradesh GeoJSON • Click any district to inspect live issues
        </span>
        <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
          <span style={{ color: "var(--text-secondary)" }}>○ 0 Issues</span>
          <span style={{ color: "var(--urgency-3)" }}>● Low</span>
          <span style={{ color: "var(--urgency-4)" }}>● Elevated</span>
          <span style={{ color: "var(--accent-primary)", fontWeight: 700 }}>
            ● Surge / Hotspot
          </span>
        </div>
      </div>
    </div>
  );
}
