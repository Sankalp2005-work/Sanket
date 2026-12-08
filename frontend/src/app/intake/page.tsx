"use client";

import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  BrowserDictation,
  Button,
  ComplaintJourneyTracker,
  ConfidenceBar,
  ErrorBanner,
  LiveTriagePreview,
  LoadingSkeleton,
  PhotoUpload,
  StatusChip,
  UrgencyBadge,
  VoiceRecorder,
  type DictationValue,
  type UrgencyLevel,
} from "@/components";
import FilingContactFields from "@/components/FilingContactFields";
import {
  ApiError,
  fetchGrievanceById,
  submitPhotoGrievance,
  submitTextGrievance,
  submitVoiceGrievance,
  submitVoiceTranscript,
  type GrievanceCreateResponse,
  type FilingContact,
  type FilingSource,
  type GrievanceDetail,
  type IntakeLanguage,
} from "@/lib/api";
import { displayDistrict } from "@/lib/districts";

type InputTab = "text" | "voice" | "photo";
const INTAKE_MODES = [
  { id: "text", label: "लिखकर · Text" },
  { id: "voice", label: "बोलकर · Voice Note" },
  { id: "photo", label: "फ़ोटो · Photo" },
] as const;

// A QR poster or a link from a CSC/office can name the place: /intake?district=Lucknow&ward=12.
// It only pre-fills the start of the text; the citizen can change it. Letters, digits,
// spaces and a few marks only, so a crafted link cannot inject anything odd.
const cleanPlace = (v: string | null) =>
  (v ?? "").replace(/[^\p{L}\p{N} .,-]/gu, "").trim().slice(0, 40);

function placePrefix(params: URLSearchParams): string {
  const district = cleanPlace(params.get("district"));
  const ward = cleanPlace(params.get("ward"));
  if (!district) return "";
  return ward ? `${district} ward ${ward}: ` : `${district}: `;
}

function detectFilingSource(params: URLSearchParams): FilingSource {
  const raw = params.get("source");
  if (raw === "qr" || raw === "pwa" || raw === "web") return raw;
  if (
    typeof window !== "undefined" &&
    (window.matchMedia?.("(display-mode: standalone)").matches ||
      Boolean((window.navigator as { standalone?: boolean }).standalone))
  ) {
    return "pwa";
  }
  return "web";
}
const MAX_CHARS = 5000;
const EMPTY_DICTATION: DictationValue = { text: "", confidence: null, edited: false };

const safetyBanner = {
  padding: "12px 14px",
  borderRadius: "var(--radius-md)",
  border: "1px solid var(--status-reopened)",
  backgroundColor: "var(--status-reopened-bg)",
  color: "var(--status-reopened)",
  fontWeight: 600,
  fontSize: "0.9375rem",
} as const;

export default function IntakePage() {
  const [params] = useSearchParams();
  const prefix = placePrefix(params);
  const filingSource = detectFilingSource(params);
  const [activeTab, setActiveTab] = useState<InputTab>(() => {
    const mode = params.get("mode");
    return mode === "voice" || mode === "photo" ? mode : "text";
  });

  // Text state
  const [text, setText] = useState(prefix);
  const [language, setLanguage] = useState<IntakeLanguage>("auto");

  // Voice state
  const [voiceFile, setVoiceFile] = useState<Blob | File | null>(null);
  const [voiceFilename, setVoiceFilename] = useState<string | null>(null);
  const [voiceDialect, setVoiceDialect] = useState<string>("auto");
  const [dictation, setDictation] = useState<DictationValue>(EMPTY_DICTATION);

  // Photo state
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoCaption, setPhotoCaption] = useState(prefix);

  // Optional mobile number for the receipt (citizen or CSC helper)
  const [contact, setContact] = useState<FilingContact>({});

  // Submission & pipeline tracking
  const [submitting, setSubmitting] = useState(false);
  const [stageLabel, setStageLabel] = useState<string | null>(null);
  const [errorState, setErrorState] = useState<{
    title: string;
    message: string;
  } | null>(null);
  const [receipt, setReceipt] = useState<GrievanceCreateResponse | null>(null);
  const navigate = useNavigate();
  const [detail, setDetail] = useState<GrievanceDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [showTracker, setShowTracker] = useState(false);
  const [copied, setCopied] = useState(false);

  const trimmedLength = text.trim().length;

  const handleApiError = (err: unknown) => {
    if (err instanceof ApiError) {
      if (err.statusCode >= 500) {
        setErrorState({
          title: `सर्वर में दिक्कत · Server error (${err.statusCode})`,
          message:
            "आपकी शिकायत अभी सेव नहीं हो पाई। थोड़ी देर बाद फिर भेजें या 1076 पर कॉल करें। · Your complaint could not be saved. Please try again in a moment or call 1076.",
        });
      } else if (err.statusCode === 429) {
        setErrorState({
          title: "थोड़ी देर रुकें · Please slow down (429)",
          message: err.message,
        });
      } else {
        setErrorState({
          title: `कृपया जाँचें · Please check (${err.statusCode})`,
          message: err.message,
        });
      }
    } else {
      setErrorState({
        title: "इंटरनेट से संपर्क नहीं · No connection",
        message:
          "SANKET तक नहीं पहुँच पाए। इंटरनेट जाँचकर फिर भेजें, या 1076 पर कॉल करें। · Could not reach SANKET. Check your internet and try again, or call 1076.",
      });
    }
  };

  const contactPayload = (): FilingContact => {
    const phone = (contact.contact_phone ?? "").trim();
    return phone
      ? {
          contact_phone: phone,
          contact_consent: Boolean(contact.contact_consent),
          assisted: Boolean(contact.assisted),
          source: filingSource,
        }
      : { assisted: Boolean(contact.assisted), source: filingSource };
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorState(null);
    if ((contact.contact_phone ?? "").trim() && !contact.contact_consent) {
      setErrorState({
        title: "Consent needed",
        message:
          "मोबाइल नंबर पर रसीद के लिए सहमति का बॉक्स चुनें, या नंबर हटा दें। Tick the consent box to get the receipt on this number, or clear the number.",
      });
      return;
    }

    if (activeTab === "text") {
      if (trimmedLength === 0) {
        setErrorState({
          title: "कृपया जाँचें · Please check",
          message:
            "Please enter your grievance description before submitting (cannot be empty).",
        });
        return;
      }
      if (trimmedLength > MAX_CHARS) {
        setErrorState({
          title: "कृपया जाँचें · Please check",
          message: `Grievance text is ${trimmedLength} characters. Maximum allowed is ${MAX_CHARS} characters.`,
        });
        return;
      }
      setSubmitting(true);
      setStageLabel("Redacting PII → Recording → Extracting → Routing...");
      try {
        const result = await submitTextGrievance({ text, language, ...contactPayload() });
        setReceipt(result);
        setDetail(null);
      } catch (err) {
        handleApiError(err);
      } finally {
        setSubmitting(false);
        setStageLabel(null);
      }
      return;
    }

    if (activeTab === "voice" && !voiceFile && dictation.text.trim()) {
      if (dictation.text.trim().length > MAX_CHARS) {
        setErrorState({
          title: "कृपया जाँचें · Please check",
          message: `Transcript is longer than ${MAX_CHARS} characters.`,
        });
        return;
      }
      setSubmitting(true);
      setStageLabel("Normalising Dialect → Redacting PII → Extracting → Routing...");
      try {
        const result = await submitVoiceTranscript({
          transcript: dictation.text,
          confidence: dictation.confidence,
          edited: dictation.edited,
          language_hint: voiceDialect as "auto" | "hi" | "awadhi" | "bhojpuri" | "en",
          ...contactPayload(),
        });
        setReceipt(result);
        setDetail(null);
    setShowTracker(false);
      } catch (err) {
        handleApiError(err);
      } finally {
        setSubmitting(false);
        setStageLabel(null);
      }
      return;
    }

    if (activeTab === "voice") {
      if (!voiceFile || !voiceFilename) {
        setErrorState({
          title: "कृपया जाँचें · Please check",
          message: "Speak your complaint, or record / upload an audio file first.",
        });
        return;
      }
      setSubmitting(true);
      setStageLabel("Transcribing → Normalising Dialect → Redacting PII → Routing...");
      try {
        const result = await submitVoiceGrievance(
          voiceFile,
          voiceFilename,
          voiceDialect,
          contactPayload()
        );
        setReceipt(result);
        setDetail(null);
      } catch (err) {
        handleApiError(err);
      } finally {
        setSubmitting(false);
        setStageLabel(null);
      }
      return;
    }

    if (!photoFile) {
      setErrorState({
        title: "कृपया जाँचें · Please check",
        message: "Please select a civic-issue photo before submitting.",
      });
      return;
    }
    setSubmitting(true);
    setStageLabel("Stripping EXIF → Tagging Civic Evidence → Redacting Caption → Routing...");
    try {
      const result = await submitPhotoGrievance(photoFile, photoCaption, contactPayload());
      setReceipt(result);
      setDetail(null);
    } catch (err) {
      handleApiError(err);
    } finally {
      setSubmitting(false);
      setStageLabel(null);
    }
  };

  const handleLoadDetail = async () => {
    if (!receipt) return;
    setLoadingDetail(true);
    setErrorState(null);
    try {
      const fetched = await fetchGrievanceById(receipt.grievance_id, receipt.receipt_token);
      setDetail(fetched);
    } catch (err) {
      handleApiError(err);
    } finally {
      setLoadingDetail(false);
    }
  };

  useEffect(() => {
    if (!receipt) return;
    let cancelled = false;
    let attempts = 0;
    const maxAttempts = 12;

    const poll = async (): Promise<boolean> => {
      try {
        const fetched = await fetchGrievanceById(receipt.grievance_id, receipt.receipt_token);
        if (cancelled) return true;
        setDetail(fetched);
        return fetched.processing_stage !== "processing";
      } catch {
        return false;
      }
    };

    const timer = window.setInterval(() => {
      attempts += 1;
      void poll().then((done) => {
        if (done || attempts >= maxAttempts) {
          window.clearInterval(timer);
        }
      });
    }, 1500);

    void poll().then((done) => {
      if (done) window.clearInterval(timer);
    });

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [receipt]);

  const handleReset = () => {
    setText(prefix);
    setLanguage("auto");
    setVoiceFile(null);
    setVoiceFilename(null);
    setVoiceDialect("auto");
    setDictation(EMPTY_DICTATION);
    setPhotoFile(null);
    setPhotoCaption(prefix);
    setContact({});
    setCopied(false);
    setReceipt(null);
    setDetail(null);
    setErrorState(null);
    setStageLabel(null);
  };

  return (
    <div className="sanket-journey">
      <header className="sanket-journey-heading">
        <h1>
          शिकायत दर्ज करें · File a complaint
        </h1>
        <p>
          समस्या, जगह और कब से दिक्कत है, बताइए।{" "}
          <span lang="en">Describe what happened, where it happened and when it started.</span>
        </p>
      </header>

      {errorState && (
        <ErrorBanner
          title={errorState.title}
          message={errorState.message}
          dismissible
          onDismiss={() => setErrorState(null)}
        />
      )}

      {!receipt ? (
        <form
          onSubmit={(e) => void handleSubmit(e)}
          className="sanket-intake-form"
        >
          <div
            className="sanket-intake-modes"
            role="tablist"
            aria-label="शिकायत का तरीका · Complaint format"
            onKeyDown={(event) => {
              if (submitting) return;
              const index = INTAKE_MODES.findIndex((mode) => mode.id === activeTab);
              const last = INTAKE_MODES.length - 1;
              const nextIndex = {
                ArrowLeft: index === 0 ? last : index - 1,
                ArrowRight: index === last ? 0 : index + 1,
                Home: 0,
                End: last,
              }[event.key];
              if (nextIndex === undefined) return;
              event.preventDefault();
              const next = INTAKE_MODES[nextIndex].id;
              setActiveTab(next);
              setErrorState(null);
              document.getElementById(`intake-mode-${next}`)?.focus();
            }}
          >
            {INTAKE_MODES.map((tab) => (
              <Button
                key={tab.id}
                id={`intake-mode-${tab.id}`}
                type="button"
                role="tab"
                aria-controls="intake-mode-panel"
                aria-selected={activeTab === tab.id}
                tabIndex={activeTab === tab.id ? 0 : -1}
                variant={activeTab === tab.id ? "primary" : "secondary"}
                size="md"
                disabled={submitting}
                style={{ minHeight: 44 }}
                onClick={() => {
                  setActiveTab(tab.id);
                  setErrorState(null);
                }}
              >
                {tab.label}
              </Button>
            ))}
          </div>

          <div id="intake-mode-panel" role="tabpanel" aria-labelledby={`intake-mode-${activeTab}`} className="sanket-intake-panel">
            {activeTab === "text" && (
              <>
                <div style={{ display: "grid", gap: 6 }}>
                  <label
                    htmlFor="grievance-language"
                    style={{
                      fontSize: "0.875rem",
                      fontWeight: 600,
                      color: "var(--text-secondary)",
                    }}
                  >
                    भाषा · Language
                  </label>
                  <select
                    id="grievance-language"
                    value={language}
                    onChange={(e) =>
                      setLanguage(e.target.value as IntakeLanguage)
                    }
                    disabled={submitting}
                    style={{
                      backgroundColor: "var(--bg-canvas)",
                      color: "var(--text-primary)",
                      border: "1px solid var(--border-strong)",
                      borderRadius: "var(--radius-sm)",
                      padding: "9px 12px",
                      fontSize: "0.875rem",
                      maxWidth: 280,
                    }}
                  >
                    <option value="auto">अपने आप पहचानें · Auto-detect</option>
                    <option value="hi">Hindi (हिन्दी)</option>
                    <option value="en">English</option>
                    <option value="ur">Urdu (اردو)</option>
                    <option value="awadhi">Awadhi (अवधी)</option>
                    <option value="bhojpuri">Bhojpuri (भोजपुरी)</option>
                  </select>
                </div>

                <div style={{ display: "grid", gap: 6 }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <label
                      htmlFor="grievance-text"
                      style={{
                        fontSize: "0.875rem",
                        fontWeight: 600,
                        color: "var(--text-secondary)",
                      }}
                    >
                      आपकी समस्या क्या है? · Your complaint
                    </label>
                    <span
                      style={{
                        fontSize: "0.75rem",
                        fontFamily: "var(--font-mono)",
                        color:
                          trimmedLength > MAX_CHARS
                            ? "var(--error-text)"
                            : "var(--text-muted)",
                      }}
                    >
                      {trimmedLength} / {MAX_CHARS}
                    </span>
                  </div>

                  <textarea
                    id="grievance-text"
                    rows={6}
                    value={text}
                    onChange={(e) => setText(e.target.value)}
                    disabled={submitting}
                    placeholder="अपनी शिकायत यहाँ लिखें (उदाहरण: वार्ड 12 का हैंडपंप 3 महीने से खराब है)..."
                    style={{
                      width: "100%",
                      backgroundColor: "var(--bg-canvas)",
                      color: "var(--text-primary)",
                      border: "1px solid var(--border-strong)",
                      borderRadius: "var(--radius-sm)",
                      padding: 12,
                      fontSize: "0.9375rem",
                      fontFamily: "var(--font-sans)",
                      resize: "vertical",
                    }}
                  />
                </div>

                <LiveTriagePreview
                  text={text}
                  citizen
                  title="आपकी शिकायत कहाँ जाएगी · Where it will go"
                  subtitle="लिखते-लिखते अंदाज़ा; भेजने तक कुछ सेव नहीं होता · Live preview; nothing is saved until you submit"
                />
              </>
            )}

            {activeTab === "voice" && (
              <div style={{ display: "grid", gap: 14 }}>
                <div style={{ display: "grid", gap: 6 }}>
                  <label
                    htmlFor="voice-dialect"
                    style={{
                      fontSize: "0.875rem",
                      fontWeight: 600,
                      color: "var(--text-secondary)",
                    }}
                  >
                    आप किस भाषा में बोलेंगे? · Spoken language
                  </label>
                  <select
                    id="voice-dialect"
                    value={voiceDialect}
                    onChange={(e) => setVoiceDialect(e.target.value)}
                    disabled={submitting}
                    style={{
                      backgroundColor: "var(--bg-canvas)",
                      color: "var(--text-primary)",
                      border: "1px solid var(--border-strong)",
                      borderRadius: "var(--radius-sm)",
                      padding: "9px 12px",
                      fontSize: "0.875rem",
                      maxWidth: 280,
                    }}
                  >
                    <option value="auto">अपने आप पहचानें · Auto-detect</option>
                    <option value="hi">Hindi (हिन्दी)</option>
                    <option value="awadhi">Awadhi (अवधी)</option>
                    <option value="bhojpuri">Bhojpuri (भोजपुरी)</option>
                    <option value="en">English</option>
                  </select>
                </div>

                <div style={{ display: "grid", gap: 8 }}>
                  <span
                    style={{
                      fontSize: "0.875rem",
                      fontWeight: 600,
                      color: "var(--text-secondary)",
                    }}
                  >
                    माइक दबाकर बोलें · Tap the mic and speak
                  </span>
                  <BrowserDictation
                    value={dictation}
                    onChange={setDictation}
                    lang={voiceDialect === "en" ? "en-IN" : "hi-IN"}
                    disabled={submitting || voiceFile !== null}
                  />
                </div>

                {dictation.text.trim().length > 0 && !voiceFile && (
                  <LiveTriagePreview
                    text={dictation.text}
                    citizen
                    title="आपकी शिकायत कहाँ जाएगी · Where it will go"
                    subtitle="भेजने तक कुछ सेव नहीं होता · Nothing is saved until you submit"
                  />
                )}

                <span
                  style={{
                    fontSize: "0.875rem",
                    fontWeight: 600,
                    color: "var(--text-secondary)",
                  }}
                >
                  या आवाज़ रिकॉर्ड करके भेजें · Or record a voice note
                </span>
                <VoiceRecorder
                  disabled={submitting}
                  selectedFilename={voiceFilename}
                  onSelectAudio={(blob, name) => {
                    setVoiceFile(blob);
                    setVoiceFilename(name);
                  }}
                />
              </div>
            )}

            {activeTab === "photo" && (
              <PhotoUpload
                disabled={submitting}
                selectedFile={photoFile}
                caption={photoCaption}
                onSelectFile={setPhotoFile}
                onCaptionChange={setPhotoCaption}
              />
            )}
          </div>

          <FilingContactFields value={contact} onChange={setContact} disabled={submitting} />

          {submitting && (
            <div role="status" style={{ display: "grid", gap: 8 }}>
              {stageLabel && (
                <div
                  style={{
                    fontSize: "0.8125rem",
                    fontFamily: "var(--font-mono)",
                    color: "var(--accent-primary)",
                  }}
                >
                  {stageLabel}
                </div>
              )}
              <LoadingSkeleton variant="block" lines={2} />
            </div>
          )}

          <div className="sanket-intake-actions">
            <Button
              type="button"
              variant="secondary"
              disabled={submitting}
              onClick={handleReset}
            >
              मिटाएँ · Clear
            </Button>
            <Button type="submit" variant="primary" size="lg" loading={submitting}>
              {submitting ? "भेजी जा रही है… · Sending" : "शिकायत भेजें · Submit Grievance"}
            </Button>
          </div>
        </form>
      ) : (
        <section
          style={{
            backgroundColor: "var(--bg-surface)",
            border: "1px solid var(--border-strong)",
            borderRadius: "var(--radius-md)",
            padding: 22,
            display: "grid",
            gap: 16,
          }}
        >
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: 12,
            }}
          >
            <div>
              <div
                style={{
                  fontSize: "0.75rem",
                  color: "var(--text-muted)",
                  textTransform: "uppercase",
                  letterSpacing: "0.05em",
                }}
              >
                शिकायत दर्ज हो गई · Complaint registered
              </div>
              <div
                style={{
                  fontSize: "1.375rem",
                  fontWeight: 700,
                  fontFamily: "var(--font-mono)",
                  color: "var(--accent-primary)",
                  marginTop: 4,
                }}
              >
                {receipt.ticket_id}
              </div>
              <div style={{ fontSize: "0.875rem", color: "var(--text-secondary)", marginTop: 4 }}>
                यह नंबर लिख लें या सेव करें: इसी से स्थिति देखें। · Save this number to check the status.
              </div>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 8 }}>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    void navigator.clipboard
                      ?.writeText(receipt.ticket_id)
                      .then(() => setCopied(true))
                      .catch(() => setCopied(false));
                  }}
                >
                  {copied ? "✓ कॉपी हो गया · Copied" : "📋 नंबर कॉपी करें · Copy"}
                </Button>
                <a
                  href={`https://wa.me/?text=${encodeURIComponent(
                    `मेरी SANKET शिकायत: ${receipt.ticket_id}. स्थिति: ${window.location.origin}/track/${receipt.ticket_id}`
                  )}`}
                  target="_blank"
                  rel="noreferrer"
                  style={{ display: "inline-flex" }}
                >
                  <Button size="sm" variant="secondary">💬 WhatsApp पर सेव करें · Save on WhatsApp</Button>
                </a>
                <Link to={`/track/${receipt.ticket_id}`} style={{ display: "inline-flex" }}>
                  <Button size="sm" variant="secondary">🔎 स्थिति देखें · Track</Button>
                </Link>
              </div>
              {receipt.safety_alert && (
                <div role="alert" data-testid="safety-alert" style={{ ...safetyBanner, marginTop: 8 }}>
                  🚨 {receipt.safety_alert}
                </div>
              )}
              {receipt.phone_code && (
                <div style={{ fontSize: "0.8125rem", color: "var(--text-secondary)", marginTop: 2 }}>
                  📞 फ़ोन कोड · Phone code (helpline keypad):{" "}
                  <strong style={{ fontFamily: "var(--font-mono)" }}>{receipt.phone_code}</strong>
                </div>
              )}
              {receipt.contact_linked && (
                <div data-testid="receipt-sent" style={{ fontSize: "0.8125rem", color: "var(--text-secondary)", marginTop: 2 }}>
                  📱 रसीद आपके मोबाइल पर भेजी गई · Receipt sent to{" "}
                  <strong style={{ fontFamily: "var(--font-mono)" }}>{receipt.contact_linked}</strong>
                  {" "}· उस नंबर से <code>START {receipt.ticket_id}</code> भेजकर या कॉल करके अपडेट चालू करें
                </div>
              )}
            </div>
            <StatusChip status={detail?.status ?? receipt.status} />
          </div>

          {receipt.abstention_reason && (
            <p style={{ margin: 0, fontSize: "0.9375rem", color: "var(--text-secondary)" }}>
              👤 एक अधिकारी आपकी शिकायत पढ़कर सही विभाग चुनेंगे। · An officer will read your complaint and pick
              the right department.
            </p>
          )}

          <details>
            <summary style={{ cursor: "pointer", fontSize: "0.8125rem", color: "var(--text-muted)", minHeight: 32 }}>
              तकनीकी विवरण · Technical details
            </summary>
          <div style={{ display: "grid", gap: 12, marginTop: 10 }}>
          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
              gap: 12,
              padding: 12,
              backgroundColor: "var(--bg-canvas)",
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--border-subtle)",
              fontSize: "0.875rem",
            }}
          >
            <div>
              <span style={{ color: "var(--text-muted)" }}>Database ID: </span>
              <span style={{ fontFamily: "var(--font-mono)" }}>
                #{receipt.grievance_id}
              </span>
            </div>
            <div>
              <span style={{ color: "var(--text-muted)" }}>
                Detected Language:{" "}
              </span>
              <span style={{ fontFamily: "var(--font-mono)" }}>
                {receipt.detected_language}
              </span>
            </div>
            {receipt.transcription_confidence !== undefined &&
              receipt.transcription_confidence !== null && (
                <ConfidenceBar
                  label="ASR Confidence"
                  value={receipt.transcription_confidence * 100}
                />
              )}
            {receipt.tag_confidence !== undefined &&
              receipt.tag_confidence !== null && (
                <ConfidenceBar
                  label="Vision Tag Confidence"
                  value={receipt.tag_confidence * 100}
                />
              )}
          </div>

          {receipt.redacted_text && (
            <div
              style={{
                padding: 12,
                backgroundColor: "var(--bg-canvas)",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--border-subtle)",
                display: "grid",
                gap: 4,
              }}
            >
              <span
                style={{
                  fontSize: "0.75rem",
                  color: "var(--text-muted)",
                  textTransform: "uppercase",
                }}
              >
                Post-Redaction Input / Transcript
              </span>
              <span style={{ fontSize: "0.9375rem" }}>
                {receipt.redacted_text}
              </span>
            </div>
          )}

          {receipt.evidence_tags && receipt.evidence_tags.length > 0 && (
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              {receipt.evidence_tags.map((tag) => (
                <span
                  key={tag}
                  style={{
                    fontFamily: "var(--font-mono)",
                    fontSize: "0.75rem",
                    padding: "3px 10px",
                    borderRadius: "var(--radius-pill)",
                    backgroundColor: "var(--bg-elevated)",
                    border: "1px solid var(--border-strong)",
                    color: "var(--accent-primary)",
                  }}
                >
                  #{tag}
                </span>
              ))}
            </div>
          )}

          {receipt.abstention_reason && (
            <ErrorBanner
              title="Routed to Human Review"
              message={receipt.abstention_reason}
            />
          )}

          </div>
          </details>

          {loadingDetail && <LoadingSkeleton variant="card" />}

          {detail && (
            <div
              style={{
                padding: 14,
                backgroundColor: "var(--bg-canvas)",
                borderRadius: "var(--radius-sm)",
                border: "1px solid var(--border-subtle)",
                fontSize: "0.875rem",
                display: "grid",
                gap: 8,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: 8,
                }}
              >
                <span style={{ fontWeight: 600, color: "var(--text-secondary)" }}>
                  कहाँ भेजी गई · Where it went
                </span>
                {detail.urgency_score && (
                  <UrgencyBadge
                    level={
                      Math.min(
                        5,
                        Math.max(1, detail.urgency_score)
                      ) as UrgencyLevel
                    }
                  />
                )}
              </div>
              <div>
                <strong>Department:</strong>{" "}
                {detail.department_name ?? "अधिकारी तय करेंगे · Officer to assign"} |{" "}
                <strong>District:</strong>{" "}
                {displayDistrict(detail.district_name) ?? "—"} |{" "}
                <strong>समय-सीमा · Due in:</strong>{" "}
                {detail.sla_days !== null ? `${detail.sla_days} दिन · days` : "—"}
              </div>
              {detail.routing_reason && (
                <div style={{ color: "var(--text-secondary)" }}>
                  <strong>Reason:</strong> {detail.routing_reason}
                </div>
              )}
            </div>
          )}

          <div
            aria-label="SANKET Sahayak"
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              gap: 12,
              flexWrap: "wrap",
              padding: 14,
              borderRadius: "var(--radius-sm)",
              border: "1px solid var(--accent-primary-border)",
              backgroundColor: "var(--accent-primary-soft)",
            }}
          >
            <div style={{ display: "grid", gap: 2, flex: "1 1 260px" }}>
              <strong style={{ fontSize: "0.9375rem" }}>
                SANKET सहायक · 24×7 AI helpline
              </strong>
              <span style={{ fontSize: "0.8125rem", color: "var(--text-secondary)" }}>
                आगे क्या होगा, कब तक, और तब तक क्या करें: अपनी आवाज़ में पूछें। · Ask by voice what
                happens next and by when, or add details for the officer.
              </span>
            </div>
            <Button
              onClick={() =>
                navigate(`/sahayak/${receipt.ticket_id}`, { state: { autoStart: true } })
              }
            >
              📞 AI सहायक से बात करें · Talk to Sahayak
            </Button>
          </div>

          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <Button
              variant="secondary"
              size="sm"
              loading={loadingDetail}
              onClick={() => void handleLoadDetail()}
            >
              🔄 ताज़ा करें · Refresh
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => setShowTracker(true)}
            >
              शिकायत का सफ़र देखें · Track journey
            </Button>
            <Button variant="secondary" size="sm" onClick={handleReset}>
              नई शिकायत · File another
            </Button>
          </div>
        </section>
      )}

      {showTracker && receipt && (
        <ComplaintJourneyTracker
          grievanceId={receipt.grievance_id}
          receiptToken={receipt.receipt_token}
          initialDetail={detail}
          mode="modal"
          onClose={() => setShowTracker(false)}
          onUpdated={(updated) => setDetail(updated)}
        />
      )}
    </div>
  );
}
