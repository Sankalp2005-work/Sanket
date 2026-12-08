/**
 * Browser speech: recognition (Web Speech API) and synthesis (speechSynthesis).
 *
 * Both run in the citizen's browser. Recognition sends audio to the browser's speech
 * service (Edge: Microsoft, Chrome: Google); synthesis uses the voices installed in the
 * browser or OS. Nothing here talks to the SANKET API.
 */

// The Web Speech recognition API is not in TypeScript's DOM library; declare the part we use.
export interface SpeechAlternative {
  transcript: string;
  confidence: number;
}
export interface SpeechResult {
  isFinal: boolean;
  0: SpeechAlternative;
}
export interface SpeechResultEvent {
  resultIndex: number;
  results: { length: number; [index: number]: SpeechResult };
}
export interface SpeechErrorEvent {
  error: string;
}
export interface Recognizer {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((ev: SpeechResultEvent) => void) | null;
  onerror: ((ev: SpeechErrorEvent) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
}
export type RecognizerCtor = new () => Recognizer;

export function getRecognizerCtor(): RecognizerCtor | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as {
    SpeechRecognition?: RecognizerCtor;
    webkitSpeechRecognition?: RecognizerCtor;
  };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

export const RECOGNITION_ERROR_TEXT: Record<string, string> = {
  "not-allowed": "Microphone permission was denied. Allow the microphone for this site and try again.",
  "service-not-allowed": "This browser does not allow speech recognition here. Use Edge or Chrome.",
  network: "Speech recognition needs an internet connection (the browser sends audio to its speech service).",
  "no-speech": "No speech was heard. Speak closer to the microphone and try again.",
  "audio-capture": "No microphone was found.",
  "language-not-supported": "This browser cannot recognise the selected language.",
};

// ------------------------------------------------------------------ synthesis

export function canSpeak(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

/** Best installed voice for a language: natural/online voices first (e.g. Edge "Microsoft Swara Online"). */
export function pickVoice(lang: "hi" | "en"): SpeechSynthesisVoice | null {
  if (!canSpeak()) return null;
  const voices = window.speechSynthesis.getVoices();
  const want = lang === "hi" ? ["hi-in", "hi"] : ["en-in", "en-gb", "en-us", "en"];
  const score = (v: SpeechSynthesisVoice) => {
    const l = v.lang.toLowerCase().replace("_", "-");
    const langRank = want.findIndex((w) => l === w || l.startsWith(`${w}-`));
    if (langRank < 0) return -1;
    const name = v.name.toLowerCase();
    const quality = /natural|online|neural/.test(name) ? 20 : /google/.test(name) ? 10 : 0;
    return 100 - langRank * 10 + quality;
  };
  let best: SpeechSynthesisVoice | null = null;
  let bestScore = -1;
  for (const v of voices) {
    const s = score(v);
    if (s > bestScore) {
      best = v;
      bestScore = s;
    }
  }
  return best;
}

/** Short pieces speak more reliably (Chrome drops long utterances) and allow quicker barge-in. */
export function splitForSpeech(text: string): string[] {
  return text
    .split(/(?<=[।.!?])\s+/u)
    .map((s) => s.trim())
    .filter(Boolean);
}

/**
 * Speak text and resolve when done (or cancelled). Resolves immediately if the browser
 * cannot speak. A per-sentence timeout guards against browsers that never fire `onend`.
 */
let speechGeneration = 0;

export function speak(text: string, lang: "hi" | "en"): Promise<void> {
  if (!canSpeak() || !text.trim()) return Promise.resolve();
  const synth = window.speechSynthesis;
  synth.cancel();
  speechGeneration += 1;
  const generation = speechGeneration;
  const voice = pickVoice(lang);
  const parts = splitForSpeech(text);
  return new Promise((resolve) => {
    let index = 0;
    const next = () => {
      // Cancelled (stopSpeaking or a newer speak): never resume on a late timer or event.
      if (index >= parts.length || generation !== speechGeneration) {
        resolve();
        return;
      }
      const part = parts[index];
      index += 1;
      const u = new SpeechSynthesisUtterance(part);
      u.lang = voice?.lang ?? (lang === "hi" ? "hi-IN" : "en-IN");
      if (voice) u.voice = voice;
      u.rate = lang === "hi" ? 0.95 : 1;
      let settled = false;
      const done = () => {
        if (settled) return;
        settled = true;
        window.clearTimeout(guard);
        next();
      };
      const guard = window.setTimeout(done, 1500 + part.length * 120);
      u.onend = done;
      u.onerror = (ev) => {
        // "interrupted"/"canceled" mean the caller stopped us: finish the whole reply.
        if (ev.error === "interrupted" || ev.error === "canceled") {
          window.clearTimeout(guard);
          settled = true;
          resolve();
          return;
        }
        done();
      };
      synth.speak(u);
    };
    next();
  });
}

export function stopSpeaking(): void {
  speechGeneration += 1;
  if (canSpeak()) window.speechSynthesis.cancel();
}
