# SANKET — Google Drive + Google Colab AI Inference Plan

This folder provides a **Google Drive–backed Google Colab deployment** for **SANKET**. All open-source AI models and dataset updates are downloaded **once into your Google Drive** (`MyDrive/SANKET_Models/` and `MyDrive/SANKET_Datasets/`), and every Colab session mounts Drive and loads the models directly from Drive—eliminating repeated 13+ GB downloads when Colab restarts.

> **Tested with the SANKET backend on 8 Dec 2026 (CPU-only session, trycloudflare tunnel):**
> - Embeddings (`/v1/embeddings`, BGE-M3) work and SANKET uses them for duplicate matching (`EMBEDDING_API_URL`).
> - Chat returned text unrelated to the prompt. The notebook now keeps `lm_head` out of int8 quantization, the likely cause; re-run and test before pointing `LLM_BASE_URL` here.
> - Speech-to-text and TTS returned HTTP 500. The server now returns the error type and message in the 500 body.
> - The tunnel URL changes each time the notebook restarts; update `backend/.env`. See `docs/INDIA_STACK.md`.

---

## 1. Contents of This Folder

| File | Purpose |
| :--- | :--- |
| [README.md](file:///c:/Users/sankalp/Desktop/iiit/Google%20Colab/README.md) | Architecture & deployment guide for storing SANKET's models in Google Drive and serving them from Colab T4 GPU. |
| [SANKET_Colab_AI_Server.ipynb](file:///c:/Users/sankalp/Desktop/iiit/Google%20Colab/SANKET_Colab_AI_Server.ipynb) | Ready-to-upload notebook: mounts Google Drive, downloads models to Drive (only if missing), loads them offline from Drive onto T4 GPU, starts FastAPI + Cloudflare HTTPS tunnel, prints `backend/.env` keys, and runs self-tests. |

---

## 2. Google Drive Folder Layout

When you run the notebook, it creates and persists:

```text
MyDrive/
├── SANKET_Models/
│   ├── qwen2_5_0_5b_instruct/    # CPU NLP: Qwen/Qwen2.5-0.5B-Instruct (qint8 quantized, ~1.0 GB)
│   ├── smolvlm_500m_instruct/    # CPU Vision: HuggingFaceTB/SmolVLM-500M-Instruct (~1.0 GB)
│   ├── whisper_small/            # CPU ASR: Systran/faster-whisper-small (~0.5 GB)
│   ├── bge_m3/                   # 1024-d Embeddings: BAAI/bge-m3 (~2.3 GB)
│   ├── mms_tts_hin/              # Hindi TTS: facebook/mms-tts-hin + uroman (~0.3 GB)
│   ├── qwen2_5_vl_3b/            # (GPU mode / optional precache) Qwen/Qwen2.5-VL-3B-Instruct
│   ├── whisper_large_v3/         # (GPU mode / optional precache) Systran/faster-whisper-large-v3
│   └── indic_asr/                # (Optional) ai4bharat/indicwav2vec-hindi
└── SANKET_Datasets/
    └── sanket_dataset_updates.jsonl  # Persisted sanitized records for eval/gold_set.jsonl
```

**CPU-Only Mode Footprint:** ~7.2 GB Google Drive storage, ~8.9 GB / 12.7 GB Colab RAM.  
**T4 GPU Mode Footprint:** ~13.2 GB Google Drive storage, ~6.2 GB / 16.0 GB Colab VRAM.

---

## 3. Task-to-Model Routing & ASR vs. TTS Distinction

| Task | Direction | Drive Model Loaded | Endpoint |
| :--- | :--- | :--- | :--- |
| **NLP Canonicalisation & Hindi Briefing** | Redacted Text → JSON / Hindi Summary | `qwen2_5_vl_3b` *(4-bit, text mode)* | `POST /v1/chat/completions` |
| **Visual Evidence Classification & OCR** | EXIF-Stripped Image → JSON Tags + Signage | `qwen2_5_vl_3b` *(4-bit, vision mode)* | `POST /v1/chat/completions` |
| **Voice Speech-to-Text (ASR)** | Citizen Audio (`hi`/`awadhi`/`bhojpuri`) → Text | `whisper_large_v3` *(+ optional `indic_asr`)* | `POST /v1/audio/transcriptions` |
| **Text-to-Speech (TTS)** | Hindi Text / Daily Briefing → `.wav` Audio | `mms_tts_hin` *(separate from ASR)* | `POST /v1/audio/speech` |
| **Dedup Multilingual Embeddings** | Redacted Text → 1024-d Vector | `bge_m3` *(FP16)* | `POST /v1/embeddings` |
| **Dataset Update** | Verified Triage / Override → JSONL in Drive | `SANKET_Datasets/sanket_dataset_updates.jsonl` | `POST /v1/dataset/format-entry` |

---

## 4. Exact System Prompts Used per Task

The notebook defines `SYSTEM_PROMPTS` for:
- `canonicalise`: Strict UP Jansunwai + LGD JSON extraction (`GrievanceObject`) using only PII-redacted text.
- `vision_tagger`: Civic infrastructure tags + Ward/board OCR only (`evidence_tags`, `visible_signage`, `confidence`); strictly forbids describing faces, clothing, license plates, or ID documents.
- `hindi_briefing`: 4–5 line Devanagari *Dainik Samiksha* grounded strictly in verified numeric `source_facts`.
- `dialect_normalise`: Conservative Awadhi/Bhojpuri-to-Hindi vocabulary normalization preserving district, block, ward, and duration facts.

---

## 5. How Images Are Processed & Dataset Updates Persist in Drive

1. **Image Privacy Gate (Local):** `backend/app/services/vision_tagger.py` validates the image and strips all EXIF/GPS/camera metadata via Pillow before sending base64 pixels to Colab.
2. **Drive-Loaded Vision Tagging:** Colab's `Qwen2.5-VL-3B-Instruct` (loaded from `MyDrive/SANKET_Models/qwen2_5_vl_3b`) extracts `evidence_tags`, `visible_signage`, and `confidence` and returns JSON to SANKET.
3. **Persistent Dataset Updates in Drive:** Calling `POST /v1/dataset/format-entry` validates PII-free records into `eval/gold_set.jsonl` format and appends them to **`MyDrive/SANKET_Datasets/sanket_dataset_updates.jsonl`** so new civic photo/voice/text ground-truth cases survive Colab session resets.

---

## 6. Deployment Steps (Google Drive + Colab)

1. Upload [SANKET_Colab_AI_Server.ipynb](file:///c:/Users/sankalp/Desktop/iiit/Google%20Colab/SANKET_Colab_AI_Server.ipynb) to https://colab.research.google.com/.
2. Set **Runtime → Change runtime type → T4 GPU**.
3. Run **Cell 1** to mount Google Drive and create `MyDrive/SANKET_Models` & `MyDrive/SANKET_Datasets`.
4. Run **Cell 2** to install dependencies and `cloudflared`.
5. Run **Cell 3** to set/generate your Bearer API key (`sk-sanket-...`) and system prompts.
6. Run **Cell 4** to **download models into Google Drive** *(skipped automatically if already saved in Drive; set `FORCE_REDOWNLOAD = True` only if you want a fresh download)*.
7. Run **Cell 5** to load every model **directly from Google Drive (`local_files_only=True`)** onto the T4 GPU.
8. Run **Cell 6** (FastAPI gateway) and **Cell 7** (tunnel + `backend/.env` config printer), then paste the printed keys & URLs into local [backend/.env](file:///c:/Users/sankalp/Desktop/iiit/backend/.env).
9. Run **Cell 8** to self-test NLP, Vision, Embeddings, Hindi TTS, and Google Drive dataset persistence.
