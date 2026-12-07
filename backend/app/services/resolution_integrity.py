"""Resolution Integrity Check (RIC): is the officer's "resolved" reply real?

A complaint system is only as good as its closures. A one-line reply such as
"आवश्यक कार्यवाही कर दी गई है" ("necessary action has been taken") lets a ticket count as
disposed while nothing changed on the ground. RIC grades every resolution note before it
reaches the citizen, using deterministic, explainable checks:

- specificity: does the note report a concrete action, a date, a quantity, a responsible
  official or evidence (photo, work order)?
- boilerplate: is it only stock phrases, or a promise of future work?
- copy-paste: is it near-identical to replies already sent on *other* complaints?
- topic: does it address this complaint? Sentinel reads the note independently; a note
  that reads as another department's work, or shares nothing with the complaint, is flagged.

RIC never closes or rejects anything by itself. A flagged note needs the officer to
acknowledge the flags, and the citizen still confirms or reopens. Every score lists the
reasons behind it.
"""

import re
from dataclasses import dataclass, field
from typing import Optional, Sequence

from app.services.sentinel import SentinelModel, analyse, content_tokens
from app.services.text_norm import normalise_text, phonetic_key

RIC_VERSION = "sanket-ric-v1"

PASS_SCORE = 60
COPY_PASTE_SIMILARITY = 0.75
OFF_TOPIC_MIN_CONFIDENCE = 0.60
MIN_CONTENT_WORDS = 6

_GENERIC_PHRASES = (
    # Hindi
    "निस्तारण कर दिया", "निस्तारित कर दिया", "निस्तारित", "प्रकरण निस्तारित", "आवश्यक कार्यवाही",
    "आवश्यक कार्रवाई", "नियमानुसार कार्यवाही", "समस्या का समाधान कर दिया", "शिकायत का समाधान",
    "समाधान कर दिया गया", "कार्यवाही कर दी गई", "कार्यवाही की गई",
    # Hinglish
    "nistaran kar diya", "nistarit", "aavashyak karyavahi", "avashyak karyavahi",
    "samadhan kar diya", "karyavahi kar di gayi",
    # English
    "action taken", "necessary action", "needful done", "needful has been done", "disposed of",
    "resolved as per rules", "as per rules", "matter resolved", "issue resolved",
    "complaint resolved", "complaint disposed", "has been resolved",
)
_FUTURE_PHRASES = (
    "will be", "shall be", "would be", "under process", "being looked into", "in process",
    "जल्द ही", "शीघ्र ही", "किया जाएगा", "की जाएगी", "किए जाएंगे", "प्रक्रियाधीन", "विचाराधीन",
    "kiya jayega", "ki jayegi", "jald hi", "shighra hi",
)
_ACTION_STEMS = (
    # English (stems: "repair" matches repaired/repairing)
    "repair", "replac", "install", "clean", "clear", "fix", "restor", "reconnect", "rebor",
    "desilt", "resurfac", "inspect", "visit", "sanction", "releas", "issu", "paid", "credit",
    "deploy", "spray", "fogg", "suppl", "correct", "updat", "remov", "demolish", "refund",
    "laid", "lay", "fill", "construct", "flush", "chlorinat", "distribut", "appoint",
    "revis", "adjust", "waiv", "rectif", "conduct", "test",
    # Hindi
    "मरम्मत", "बदल", "लगा", "साफ", "सफाई", "ठीक", "बहाल", "निरीक्षण", "जांच", "जाँच", "भरवा",
    "जारी", "भुगतान", "छिड़काव", "छिडकाव", "फॉगिंग", "वितरित", "संशोधित", "दर्ज", "हटा", "चालू",
    "बनवा", "पाट", "निर्माण", "स्थापित", "उपलब्ध करा",
    # Hinglish
    "marammat", "badal", "lagwa", "lagaya", "saaf", "safai", "theek", "thik", "nirikshan",
    "jaanch", "jaach", "bharwa", "bhugtan", "chalu", "hataya", "banwa",
)
_REFERENCE_PATTERNS = (
    r"\b(?:je|ae|sdo|xen|ee|beo|anm|cho|moic|asha|bdo|sdm|tehsildar|naib)\b",
    r"\b(?:junior engineer|assistant engineer|lineman|lekhpal|supervisor|inspector|secretary)\b",
    r"(?:अवर अभियंता|सहायक अभियंता|लाइनमैन|लेखपाल|कानूनगो|तहसीलदार|पर्यवेक्षक|सचिव|चिकित्सा अधिकारी|खंड शिक्षा अधिकारी)",
    r"\b(?:work order|job card|receipt|challan|case no|order no|letter no|ref(?:erence)? no)\b",
    r"(?:कार्य आदेश|रसीद|आदेश संख्या|पत्रांक|चालान)",
)
_EVIDENCE_PATTERN = r"(?:\bphoto|\bgeo[- ]?tag|\bvideo|फोटो|फ़ोटो|वीडियो|जियो ?टैग)"
_PLACE_PATTERN = r"(?:\bward\s*(?:no\.?\s*)?\d+|वार्ड\s*(?:नं\.?|संख्या)?\s*\d+|\bmohalla\b|मोहल्ला|\bgram\b|ग्राम|\bblock\b|ब्लॉक)"
_DATE_PATTERN = (
    r"(?:\b\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?\b|\b\d{1,2}\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
    r"|(?:जनवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|सितम्बर|अक्टूबर|नवंबर|नवम्बर|दिसंबर|दिसम्बर))"
)
_NUMBER_PATTERN = r"\b\d+(?:\.\d+)?\b"

_COMPILED_REFS = tuple(re.compile(p) for p in _REFERENCE_PATTERNS)


@dataclass(frozen=True)
class IntegrityFlag:
    code: str
    severity: str  # "high" | "medium"
    message: str

    def as_dict(self) -> dict:
        return {"code": self.code, "severity": self.severity, "message": self.message}


@dataclass
class IntegrityReport:
    score: int
    verdict: str  # "specific" | "needs_review"
    flags: list[IntegrityFlag] = field(default_factory=list)
    strengths: list[str] = field(default_factory=list)
    similar_replies: int = 0
    note_department: Optional[str] = None
    version: str = RIC_VERSION

    def as_dict(self) -> dict:
        return {
            "score": self.score,
            "verdict": self.verdict,
            "flags": [f.as_dict() for f in self.flags],
            "strengths": list(self.strengths),
            "similar_replies": self.similar_replies,
            "note_department": self.note_department,
            "version": self.version,
        }

    @property
    def high_flags(self) -> list[IntegrityFlag]:
        return [f for f in self.flags if f.severity == "high"]


def _contains_any(norm: str, phrases: Sequence[str]) -> list[str]:
    return [p for p in phrases if normalise_text(p) in norm]


def _has_action(tokens: Sequence[str], norm: str) -> bool:
    for stem in _ACTION_STEMS:
        s = normalise_text(stem)
        if s.isascii():
            if any(t.startswith(s) for t in tokens):
                return True
        elif s in norm:
            return True
    return False


def _shingles(text: str, n: int = 5) -> set[str]:
    compact = re.sub(r"\s+", " ", re.sub(r"\d+", "#", normalise_text(text))).strip()
    if len(compact) <= n:
        return {compact} if compact else set()
    return {compact[i : i + n] for i in range(len(compact) - n + 1)}


def similarity(a: str, b: str) -> float:
    """Character 5-gram Jaccard similarity (digits folded so dates don't hide copy-paste)."""
    sa, sb = _shingles(a), _shingles(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _topic_keys(text: str) -> set[str]:
    words = {phonetic_key(t) or t for t in content_tokens(text)}
    concepts = {f for f in analyse(text) if f.startswith("k:") and f != "k:concept_duration"}
    return {w for w in words if len(w) > 2} | concepts


def assess_resolution(
    note: str,
    complaint_text: str,
    complaint_department: Optional[str] = None,
    sentinel: Optional[SentinelModel] = None,
    prior_notes: Sequence[str] = (),
    department_names: Optional[dict[str, str]] = None,
) -> IntegrityReport:
    """Grade an officer's resolution note for this complaint. Pure function, no I/O.

    ``prior_notes``: recent resolution notes written for *other* complaints.
    """
    names = department_names or {}
    norm = normalise_text(note)
    tokens = content_tokens(note)
    flags: list[IntegrityFlag] = []
    strengths: list[str] = []
    score = 50

    # --- specificity --------------------------------------------------------
    has_action = _has_action([t for t in re.findall(r"[a-z]+", norm)], norm)
    has_date = re.search(_DATE_PATTERN, norm) is not None
    numbers = [m for m in re.findall(_NUMBER_PATTERN, norm)]
    has_reference = any(p.search(norm) for p in _COMPILED_REFS)
    has_evidence = re.search(_EVIDENCE_PATTERN, norm) is not None
    has_place = re.search(_PLACE_PATTERN, norm) is not None
    specificity = 0
    if has_action:
        specificity += 15
        strengths.append("Reports a concrete action")
    if has_date:
        specificity += 10
        strengths.append("Gives a date")
    if numbers and not (has_date and len(numbers) <= 3):
        specificity += 5
        strengths.append("States a quantity or number")
    if has_reference:
        specificity += 10
        strengths.append("Names the responsible official or a reference")
    if has_evidence:
        specificity += 5
        strengths.append("Mentions photo or other evidence")
    if has_place:
        specificity += 5
        strengths.append("Names the place")
    score += specificity

    # --- length and boilerplate --------------------------------------------
    if len(tokens) < MIN_CONTENT_WORDS:
        score -= 30
        flags.append(
            IntegrityFlag(
                "too_short",
                "high",
                f"Only {len(tokens)} meaningful words: the citizen cannot tell what was done.",
            )
        )
    generic = _contains_any(norm, _GENERIC_PHRASES)
    if generic and specificity < 15:
        score -= 25
        flags.append(
            IntegrityFlag(
                "generic_only",
                "high",
                f'Stock phrase ("{generic[0]}") with no concrete action, date or official named.',
            )
        )
    future = _contains_any(norm, _FUTURE_PHRASES)
    if future:
        score -= 15
        flags.append(
            IntegrityFlag(
                "promise_not_done",
                "high",  # a promise is not a resolution
                f'Describes future work ("{future[0]}"), not work already done.',
            )
        )

    # --- copy-paste across complaints --------------------------------------
    similar = sum(1 for prior in prior_notes if similarity(note, prior) >= COPY_PASTE_SIMILARITY)
    # A department's standard format filled with this ticket's action, date and numbers is
    # legitimate. Reuse is only a problem when the reused text says nothing specific.
    filled_template = has_action and (has_date or has_reference) and specificity >= 25
    if similar and filled_template:
        strengths.append(f"Standard format, filled with this ticket's details ({similar} similar)")
    elif similar >= 2:
        score -= 35
        flags.append(
            IntegrityFlag(
                "copy_paste",
                "high",
                f"Near-identical to {similar} replies already sent on other complaints.",
            )
        )
    elif similar == 1:
        score -= 15
        flags.append(
            IntegrityFlag(
                "near_duplicate", "medium", "Near-identical to a reply sent on another complaint."
            )
        )

    # --- does it address this complaint? -----------------------------------
    overlap = _topic_keys(note) & _topic_keys(complaint_text)
    if overlap:
        score += 10
        strengths.append("Refers to the problem the citizen described")
    note_dept: Optional[str] = None
    if sentinel is not None and len(tokens) >= 3:  # too short to have a topic of its own
        pred = sentinel.predict(note, explain=False)
        if pred.informative:
            note_dept = pred.department
            if (
                complaint_department
                and pred.department != complaint_department
                and pred.department_confidence >= OFF_TOPIC_MIN_CONFIDENCE
            ):
                score -= 35
                flags.append(
                    IntegrityFlag(
                        "off_topic",
                        "high",
                        f"Reads as {names.get(pred.department or '', pred.department)} work "
                        f"(p={pred.department_confidence:.2f}), but the complaint is about "
                        f"{names.get(complaint_department, complaint_department)}.",
                    )
                )
    if not overlap and len(tokens) >= MIN_CONTENT_WORDS and not any(
        f.code == "off_topic" for f in flags
    ):
        score -= 15
        flags.append(
            IntegrityFlag(
                "no_overlap",
                "medium",
                "Does not mention anything from the complaint (place, object or problem).",
            )
        )

    score = max(0, min(100, score))
    verdict = (
        "specific"
        if score >= PASS_SCORE and not any(f.severity == "high" for f in flags)
        else "needs_review"
    )
    return IntegrityReport(
        score=score,
        verdict=verdict,
        flags=flags,
        strengths=strengths,
        similar_replies=similar,
        note_department=note_dept,
    )
