"use client";
import { useLocale } from "@/lib/locale";


import { useEffect, useState } from "react";

export interface PhotoUploadProps {
  disabled?: boolean;
  selectedFile: File | null;
  caption: string;
  onSelectFile: (file: File | null) => void;
  onCaptionChange: (caption: string) => void;
}

export function PhotoUpload({
  disabled = false,
  selectedFile,
  caption,
  onSelectFile,
  onCaptionChange,
}: PhotoUploadProps) {
  const { t } = useLocale();
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    if (!selectedFile) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(selectedFile);
    setPreviewUrl(url);
    return () => {
      URL.revokeObjectURL(url);
    };
  }, [selectedFile]);

  return (
    <div style={{ display: "grid", gap: 14 }}>
      <label
        style={{
          display: "grid",
          gap: 6,
          padding: 18,
          borderRadius: "var(--radius-sm)",
          border: "1px dashed var(--border-strong)",
          backgroundColor: "var(--bg-canvas)",
          textAlign: "center",
          cursor: disabled ? "not-allowed" : "pointer",
        }}
      >
        <span style={{ fontSize: "0.875rem", fontWeight: 600 }}>
          {selectedFile
            ? t(`चुनी गई`, `Selected: ${selectedFile.name}`)
            : t("📷 फ़ोटो खींचें या चुनें", "Take or choose a photo")}
        </span>
        <span style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>{t("फ़ोटो से आपकी लोकेशन और फ़ोन की जानकारी हटा दी जाती है (10 MB तक)।", "Location and phone details are removed from the photo (max 10 MB).")}</span>
        <input
          type="file"
          accept=".jpg,.jpeg,.png,.webp,image/*"
          disabled={disabled}
          style={{ display: "none" }}
          onChange={(e) => {
            const f = e.target.files?.[0] ?? null;
            onSelectFile(f);
            e.target.value = "";
          }}
        />
      </label>

      {previewUrl && (
        <div
          style={{
            display: "flex",
            justifyContent: "center",
            padding: 8,
            backgroundColor: "var(--bg-canvas)",
            borderRadius: "var(--radius-sm)",
            border: "1px solid var(--border-subtle)",
          }}
        >
          <img
            src={previewUrl}
            alt="Selected civic issue preview"
            style={{
              maxHeight: 220,
              maxWidth: "100%",
              borderRadius: "var(--radius-sm)",
              objectFit: "contain",
            }}
          />
        </div>
      )}

      <div style={{ display: "grid", gap: 6 }}>
        <label
          htmlFor="photo-caption"
          style={{
            fontSize: "0.875rem",
            fontWeight: 600,
            color: "var(--text-secondary)",
          }}
        >{t("दो शब्द लिखें (ज़रूरी नहीं)", "Short caption (optional)")}</label>
        <input
          id="photo-caption"
          type="text"
          maxLength={1000}
          value={caption}
          onChange={(e) => onCaptionChange(e.target.value)}
          disabled={disabled}
          placeholder="उदाहरण: वार्ड 12 का आंगनवाड़ी केंद्र 2 साल से अधूरा पड़ा है..."
          style={{
            backgroundColor: "var(--bg-canvas)",
            color: "var(--text-primary)",
            border: "1px solid var(--border-strong)",
            borderRadius: "var(--radius-sm)",
            padding: "9px 12px",
            fontSize: "0.875rem",
          }}
        />
      </div>
    </div>
  );
}
