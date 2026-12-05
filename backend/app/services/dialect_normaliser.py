import re
from pydantic import BaseModel, Field

# Conservative Awadhi & Bhojpuri vocabulary mapping toward standard Hindi.
# Only maps well-established dialect terms; never paraphrases or drops place names.
_DIALECT_LEXICON: list[tuple[str, str]] = [
    ("hamar", "hamara"),
    ("hamre", "hamare"),
    ("हमर", "हमारा"),
    ("हमरे", "हमारे"),
    ("हमार", "हमारा"),
    ("gaon ma", "gaon mein"),
    ("गांव मा", "गांव में"),
    ("ward ma", "ward mein"),
    ("वार्ड मा", "वार्ड में"),
    ("nal bigad ba", "handpump kharab hai"),
    ("नल बिगड़ बा", "हैंडपंप खराब है"),
    ("bigad ba", "kharab hai"),
    ("बिगड़ बा", "खराब है"),
    ("toot gayi ba", "toot gayi hai"),
    ("टूट गवा बा", "टूट गया है"),
    ("toot gawa ba", "toot gaya hai"),
    ("nahi milat ba", "nahi mil raha hai"),
    ("नाही मिलत बा", "नहीं मिल रहा है"),
    ("nikalat nahi", "nikal nahi raha hai"),
    ("निकलत नाही", "निकल नहीं रहा है"),
    ("bhar jaat hai", "bhar jata hai"),
    ("भर जात बा", "भर जाता है"),
    ("paani nahi aawat ba", "paani nahi aa raha hai"),
    ("पानी नाही आवत बा", "पानी नहीं आ रहा है"),
    ("batti gul ba", "bijli band hai"),
    ("बत्ती गुल बा", "बिजली बंद है"),
    ("kauno", "koi"),
    ("कउनो", "कोई"),
]


class NormalizationResult(BaseModel):
    raw_transcript: str
    normalized_text: str
    applied_mappings: list[str] = Field(default_factory=list)


def normalise_dialect(transcript: str) -> NormalizationResult:
    """Conservatively map Awadhi/Bhojpuri phrases to standard Hindi equivalents."""
    text = transcript.strip()
    applied: list[str] = []

    for src, dst in _DIALECT_LEXICON:
        if src.isascii():
            pattern = re.compile(rf"(?i)\b{re.escape(src)}\b")
            if pattern.search(text):
                text = pattern.sub(dst, text)
                applied.append(f"{src}->{dst}")
        else:
            if src in text:
                text = text.replace(src, dst)
                applied.append(f"{src}->{dst}")

    return NormalizationResult(
        raw_transcript=transcript,
        normalized_text=text,
        applied_mappings=applied,
    )
