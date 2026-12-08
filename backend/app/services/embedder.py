import hashlib
import math
import re
from typing import Optional, Protocol

import httpx

from app.core.config import first_configured_key, get_settings, is_configured_key

EMBEDDING_DIM = 1024

# Multilingual civic concept normalization map (Hindi Devanagari + Awadhi/Bhojpuri + Hinglish/English)
# Used by the offline fallback embedder when no hosted BGE-M3 endpoint is configured.
_CONCEPT_SYNONYMS: dict[str, tuple[str, ...]] = {
    "concept_handpump": ("handpump", "हैंडपंप", "हैंडपम्प", "हैंड पंप", "नल", "चापाकल", "chapakal", "nal"),
    "concept_broken": ("broken", "kharab", "खराब", "टूटा", "टूट", "bigad", "बंद", "band", "non-functional", "damaged", "not working", "burnt", "jal"),
    "concept_water": ("water", "paani", "पानी", "पेयजल", "जल", "jal", "drinking", "ganda", "गंदा", "dirty"),
    "concept_waterlogging": ("waterlogging", "जलभराव", "paani bhar", "पानी भर", "sewer", "सीवर", "naali", "नाली", "drain", "overflow"),
    "concept_road": ("road", "sadak", "सड़क", "pothole", "gaddha", "गड्ढा", "गड्ढे", "highway", "bridge", "पुल"),
    "concept_outage": ("outage", "batti", "बत्ती", "कटौती", "voltage", "no power", "bijli nahi", "बिजली नहीं"),
    "concept_transformer": ("transformer", "ट्रांसफार्मर", "wire", "taar", "तार", "pole", "खंभा", "current", "करंट", "sparking"),
    "concept_billing": ("billing", "bill", "invoice", "meter", "मीटर", "बिल", "tariff", "overcharging"),
    "concept_health": ("hospital", "अस्पताल", "doctor", "डॉक्टर", "medicine", "दवा", "दवाई", "phc", "chc", "dengue", "डेंगू"),
    "concept_school": ("school", "स्कूल", "विद्यालय", "teacher", "शिक्षक", "मास्टर", "anganwadi", "आंगनवाड़ी", "midday"),
    "concept_revenue": ("land", "जमीन", "भूमि", "mutation", "दाखिल", "खारिज", "lekhpal", "लेखपाल", "tehsil", "तहसील", "ration", "राशन"),
    "concept_police": (
        "police", "पुलिस", "thana", "थाना", "थाने", "थानाध्यक्ष", "daroga", "दरोगा",
        "chowki", "चौकी", "constable", "sipahi", "सिपाही", "fir", "एफआईआर", "रपट",
        "mukadma", "मुकदमा", "chori", "चोरी", "snatched", "chedkhani", "chhedkhani",
        "छेडखानी", "छेडछाड", "stalking", "dhamki", "धमकी", "maar peet", "maarpeet",
        "मारपीट", "dahej", "दहेज", "cyber", "thagi", "ठगी", "गश्त", "वसूली",
    ),
    "concept_pension": (
        "pension", "पेंशन", "पेंसन", "vridhavastha", "वृद्धावस्था", "budhapa", "बुढापा",
        "vidhwa", "विधवा", "निराश्रित", "destitute", "divyang", "दिव्यांग", "viklang",
        "विकलांग", "handicapped", "scholarship", "छात्रवृत्ति", "chhatravritti",
    ),
    "concept_sanitation": (
        "nagar nigam", "नगर निगम", "nagar palika", "नगर पालिका", "municipal", "garbage",
        "kooda", "कूडा", "कूड़ा", "kachra", "कचरा", "कूड़ाघर", "safai", "सफाई",
        "sanitation", "jhaadu", "झाडू", "झाड़ू", "aawara", "आवारा", "छुट्टा",
        "सांड़", "सांड", "bandaron", "बंदर", "stray dog", "stray cattle",
        "sulabh", "सुलभ", "public toilet", "सार्वजनिक शौचालय", "community toilet", "urinal",
    ),
    "concept_rural": (
        "awas", "आवास", "housing scheme", "manrega", "मनरेगा", "mgnrega", "job card",
        "जॉब कार्ड", "mazdoori", "मजदूरी", "rozgar", "रोजगार", "gram panchayat",
        "ग्राम पंचायत", "panchayat", "पंचायत", "pradhan", "प्रधान", "kharanja",
        "खरंजा", "खडंजा", "sachiv", "सचिव",
    ),
    "concept_duration": ("mahine", "महीने", "month", "months", "saal", "साल", "days", "दिन", "hafte", "हफ्ते"),
}

_WARD_RE = re.compile(r"(?:ward|वार्ड)\s*[-#:]?\s*(\d+)", re.IGNORECASE)


class EmbedderClient(Protocol):
    model_name: str

    def embed(self, text: str) -> list[float]:
        """Return a 1024-dimensional L2-normalized embedding vector."""
        ...


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm <= 1e-12:
        out = [0.0] * len(vec)
        out[0] = 1.0
        return out
    return [x / norm for x in vec]


def _hash_feature(token: str, weight: float, vec: list[float]) -> None:
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    idx1 = int.from_bytes(digest[:4], "little") % EMBEDDING_DIM
    idx2 = int.from_bytes(digest[4:], "little") % EMBEDDING_DIM
    sign = 1.0 if (digest[0] & 1) == 0 else -1.0
    vec[idx1] += weight
    vec[idx2] += sign * (weight * 0.5)


class LocalMultilingualCivicEmbedder:
    """Deterministic 1024-d multilingual fallback when hosted BGE-M3 is unavailable."""

    model_name = "bge-m3-local-civic-fallback-v1"

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * EMBEDDING_DIM
        lowered = text.lower().strip()

        # 1. Canonical multilingual civic concepts (weighted strongly for cross-script matching)
        tokens = set(re.findall(r"[\w\u0900-\u097F]+", lowered))
        for concept, terms in _CONCEPT_SYNONYMS.items():
            matched = any(
                (term in tokens) if (" " not in term and term.isascii()) else (term in lowered)
                for term in terms
            )
            if matched:
                _hash_feature(concept, 5.5, vec)

        # 2. Ward / locality number anchors
        for match in _WARD_RE.finditer(lowered):
            _hash_feature(f"ward_{match.group(1)}", 8.5, vec)

        # 3. Word tokens
        for tok in re.findall(r"[\w\u0900-\u097F]+", lowered):
            if len(tok) >= 2:
                _hash_feature(f"tok:{tok}", 1.0, vec)

        # 4. Character 3-grams for lexical fuzziness
        compact = re.sub(r"\s+", " ", lowered)
        for i in range(max(0, len(compact) - 2)):
            tri = compact[i : i + 3]
            _hash_feature(f"tri:{tri}", 0.25, vec)

        return _normalize(vec)


class HostedBGEM3Embedder:
    """Calls a hosted BGE-M3 OpenAI-compatible /embeddings endpoint with fallback."""

    def __init__(
        self,
        api_url: str,
        api_key: str,
        model_name: str = "BAAI/bge-m3",
        timeout_seconds: float = 10.0,
    ) -> None:
        self.api_url = api_url
        self.api_key = api_key
        self.model_name = model_name
        self.timeout_seconds = timeout_seconds
        self._fallback = LocalMultilingualCivicEmbedder()
        # Which model produced the last vector. On a failed call the vector comes from the
        # local fallback, and must not be stored or compared as a BGE-M3 vector.
        self.last_model_name = model_name

    def embed(self, text: str) -> list[float]:
        vec = self._embed_hosted(text)
        if vec is None:
            self.last_model_name = self._fallback.model_name
            return self._fallback.embed(text)
        self.last_model_name = self.model_name
        return vec

    def _embed_hosted(self, text: str) -> Optional[list[float]]:
        if not self.api_url:
            return None
        headers = {"Content-Type": "application/json"}
        if is_configured_key(self.api_key):
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(
                    self.api_url,
                    headers=headers,
                    json={"model": self.model_name, "input": text},
                )
                resp.raise_for_status()
                data = resp.json()
            raw_vec = data["data"][0]["embedding"]
            if len(raw_vec) != EMBEDDING_DIM:
                return None
            return _normalize([float(x) for x in raw_vec])
        except Exception:
            return None


def used_model_name(client: EmbedderClient) -> str:
    """The model that produced the client's most recent vector."""
    return getattr(client, "last_model_name", None) or client.model_name


def get_embedder() -> EmbedderClient:
    """Return configured BGE-M3 embedder or deterministic local fallback."""
    settings = get_settings()
    if settings.embedding_api_url:
        return HostedBGEM3Embedder(
            api_url=settings.embedding_api_url,
            api_key=first_configured_key(settings.embedding_api_key, settings.llm_api_key),
            model_name=settings.embedding_model,
            timeout_seconds=settings.embedding_timeout_seconds,
        )
    return LocalMultilingualCivicEmbedder()
