
import { useLocale } from "@/lib/locale";
import QRCode from "qrcode";
import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { Button } from "@/components";
import { fetchDistrictHeatmap } from "@/lib/api";
import { displayDistrict } from "@/lib/districts";

/**
 * Printable QR posters for gram panchayat offices, tehsils, CSC centres and bus stands. The
 * QR opens the filing page with the place already written in (/intake?district=…&ward=…),
 * so a citizen only has to describe the problem. The same poster carries the 1076 number
 * for people without a smartphone.
 */

const field: CSSProperties = {
  display: "grid",
  gap: 4,
  fontSize: "0.875rem",
  fontWeight: 600,
  color: "var(--text-secondary)",
};
const input: CSSProperties = {
  minHeight: 40,
  padding: "0 10px",
  fontSize: "0.9375rem",
  borderRadius: "var(--radius-sm)",
  border: "1px solid var(--border-strong)",
  backgroundColor: "var(--bg-canvas)",
  color: "var(--text-primary)",
};

export default function PosterPage() {
  const { t } = useLocale();
  const [districts, setDistricts] = useState<string[]>([]);
  const [district, setDistrict] = useState("Lucknow");
  const [ward, setWard] = useState("");
  const [place, setPlace] = useState("");
  const [base, setBase] = useState(() => window.location.origin);
  const [qr, setQr] = useState<string | null>(null);

  useEffect(() => {
    void fetchDistrictHeatmap()
      .then((r) => setDistricts(r.districts.map((d) => d.district_name).sort()))
      .catch(() => setDistricts([]));
  }, []);

  const link = useMemo(() => {
    const params = new URLSearchParams({ source: "qr" });
    if (district.trim()) params.set("district", district.trim());
    if (ward.trim()) params.set("ward", ward.trim());
    return `${base.replace(/\/+$/, "")}/intake?${params.toString()}`;
  }, [base, district, ward]);

  useEffect(() => {
    let cancelled = false;
    QRCode.toDataURL(link, { errorCorrectionLevel: "M", margin: 1, width: 640, color: { dark: "#171415", light: "#ffffff" } })
      .then((url) => {
        if (!cancelled) setQr(url);
      })
      .catch(() => setQr(null));
    return () => {
      cancelled = true;
    };
  }, [link]);

  const shownDistrict = displayDistrict(district.trim()) || district.trim();

  return (
    <div style={{ display: "grid", gap: 20 }}>
      <style>{`
        @media print {
          .ws-utility, .ws-header, footer, .poster-controls { display: none !important; }
          .sanket-content { padding: 0 !important; max-width: none !important; }
          .poster-sheet { box-shadow: none !important; border: none !important; margin: 0 auto !important; }
          @page { size: A4 portrait; margin: 12mm; }
        }
      `}</style>

      <header className="poster-controls" style={{ display: "grid", gap: 6 }}>
        <h1 style={{ margin: 0, fontSize: "1.375rem" }}>QR posters for offices, CSCs and public places</h1>
        <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--text-muted)" }}>
          Print and put up at the gram panchayat, tehsil, CSC centre, bus stand or ration shop. Scanning opens the
          complaint form with the place already filled in; people without a smartphone call 1076.
        </p>
      </header>

      <section
        className="poster-controls"
        style={{ display: "flex", gap: 12, flexWrap: "wrap", alignItems: "end" }}
      >
        <label style={field}>
          District
          <input
            list="poster-districts"
            value={district}
            onChange={(e) => setDistrict(e.target.value)}
            style={{ ...input, width: 220 }}
          />
          <datalist id="poster-districts">
            {districts.map((d) => (
              <option key={d} value={d}>
                {displayDistrict(d)}
              </option>
            ))}
          </datalist>
        </label>
        <label style={field}>
          Ward / village (optional)
          <input value={ward} onChange={(e) => setWard(e.target.value)} style={{ ...input, width: 160 }} />
        </label>
        <label style={field}>
          Where the poster hangs (printed only)
          <input
            value={place}
            onChange={(e) => setPlace(e.target.value)}
            placeholder="e.g. Gram Panchayat Bhawan, Chinhat"
            style={{ ...input, width: 260 }}
          />
        </label>
        <label style={field}>
          Public site address
          <input value={base} onChange={(e) => setBase(e.target.value)} style={{ ...input, width: 260 }} />
        </label>
        <Button onClick={() => window.print()}>🖨️ Print poster</Button>
      </section>

      <article
        className="poster-sheet"
        lang="hi"
        style={{
          width: "min(100%, 190mm)",
          margin: "0 auto",
          padding: "28px 28px 22px",
          display: "grid",
          gap: 16,
          justifyItems: "center",
          textAlign: "center",
          backgroundColor: "#ffffff",
          color: "#171415",
          border: "1px solid var(--border-subtle)",
          borderRadius: "var(--radius-md)",
          boxShadow: "var(--shadow-soft)",
        }}
      >
        <div style={{ fontSize: "0.95rem", letterSpacing: "0.06em", color: "#ad461f", fontWeight: 700 }}>{t("उत्तर प्रदेश जनसुनवाई", "SANKET")}</div>
        <h2 style={{ margin: 0, fontSize: "2.1rem", lineHeight: 1.2 }}>
          कोई समस्या है? QR स्कैन करें और शिकायत दर्ज करें
        </h2>
        <p style={{ margin: 0, fontSize: "1.05rem" }}>
          पानी, बिजली, सड़क, राशन, पेंशन, सफ़ाई… हिन्दी, उर्दू, अवधी या भोजपुरी में लिखें, बोलें या फ़ोटो भेजें।
        </p>
        {qr ? (
          <img src={qr} alt={`QR code: ${link}`} style={{ width: "min(70%, 92mm)", imageRendering: "pixelated" }} />
        ) : (
          <div style={{ width: 240, height: 240, display: "grid", placeItems: "center" }}>…</div>
        )}
        {(shownDistrict || place.trim()) && (
          <div style={{ fontSize: "1.1rem", fontWeight: 700 }}>
            📍 {[place.trim(), ward.trim() && `वार्ड ${ward.trim()}`, shownDistrict].filter(Boolean).join(", ")}
          </div>
        )}
        <div
          style={{
            display: "grid",
            gap: 6,
            width: "100%",
            padding: "14px 10px",
            borderRadius: 12,
            backgroundColor: "#173e34",
            color: "#ffffff",
          }}
        >
          <strong style={{ fontSize: "1.6rem" }}>📞 स्मार्टफ़ोन नहीं है? 1076 पर कॉल करें</strong>
          <span style={{ fontSize: "1rem" }}>किसी भी फ़ोन से, मुफ़्त। टिकट नंबर SMS पर मिलेगा।</span>
        </div>
        <p style={{ margin: 0, fontSize: "0.95rem" }}>{t("आपकी “हाँ” के बिना शिकायत बंद नहीं होती।", "Your complaint stays open until you confirm the fix.")}</p>
        <p style={{ margin: 0, fontSize: "0.85rem", color: "#5a5455" }}>
          आपात स्थिति में 112 · {link.replace(/^https?:\/\//, "")}
        </p>
      </article>
    </div>
  );
}
