"""Deterministic UP district / block gazetteer (Latin + Devanagari aliases).

Used three ways:
- Offline Sentinel path: resolves the district when the LLM is unreachable.
- Dual-key check: an explicit district mention that contradicts the LLM caps its
  district confidence.
- Triage preview: shows which place name was recognised.

Confidence policy (rule-based, documented, not learned):
    one district named explicitly ........ 0.95
    district inferred from a locality .... 0.85
    several different districts named .... 0.40  (ambiguous -> router abstains)
    nothing found ........................ 0.00
"""

import csv
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping, Optional

from app.services.text_norm import TOKEN_RE, WORD_CHARS, bounded_pattern, normalise_text, phonetic_key

CONF_EXPLICIT = 0.95
CONF_VIA_BLOCK = 0.85
CONF_AMBIGUOUS = 0.40
_LOCALITY_FILE = Path(__file__).resolve().parents[2] / "assets" / "up_localities.tsv"
_LOCALITY_CUES = {
    "block": r"block|ब्लॉक|ब्लाक|विकास खंड",
    "tehsil": r"tehsil|tahsil|तहसील",
}
_LOCALITY_MARKER = re.compile("|".join(_LOCALITY_CUES.values()))
_LOCALITY_ALIASES = {
    "block": {"saltaua": "saltaua gopal pur", "saltauwa gopalpur": "saltaua gopal pur"},
    "tehsil": {"mohanlal ganj": "mohanlalganj", "मोहनलालगंज": "mohanlalganj", "मोहनलाल गंज": "mohanlalganj"},
}

# Keys are the district names exactly as seeded from backend/assets/up_districts.geojson.
# Lower-cased canonical names are always aliases too; list only extra spellings here.
DISTRICT_ALIASES: dict[str, tuple[str, ...]] = {
    "Agra": ("आगरा",),
    "Aligarh": ("अलीगढ़",),
    "Allahabad": ("prayagraj", "prayag", "इलाहाबाद", "प्रयागराज"),
    "Ambedkar Nagar": ("ambedkarnagar", "अम्बेडकर नगर", "अंबेडकर नगर", "अम्बेडकरनगर"),
    "Amethi": ("अमेठी",),
    "Amroha": ("jyotiba phule nagar", "अमरोहा"),
    "Auraiya": ("औरैया",),
    "Azamgarh": ("आजमगढ़",),
    "Baghpat": ("bagpat", "बागपत"),
    "Bahraich": ("बहराइच",),
    "Ballia": ("बलिया",),
    "Balrampur": ("बलरामपुर",),
    "Banda": ("बांदा",),
    "Barabanki": ("बाराबंकी",),
    "Bareilly": ("bareli", "बरेली"),
    "Basti": ("बस्ती",),
    "Bijnor": ("बिजनौर",),
    "Budaun": ("badaun", "बदायूं"),
    "Bulandshahr": ("बुलंदशहर",),
    "Chandauli": ("चंदौली",),
    "Chitrakoot": ("chitrakut", "चित्रकूट"),
    "Deoria": ("देवरिया",),
    "Etah": ("एटा",),
    "Etawah": ("इटावा",),
    "Faizabad": ("ayodhya", "फैजाबाद", "अयोध्या"),
    "Farrukhabad": ("फर्रुखाबाद",),
    "Fatehpur": ("फतेहपुर",),
    "Firozabad": ("फिरोजाबाद",),
    "Gautam Buddha Nagar": ("gautam buddh nagar", "noida", "greater noida", "गौतम बुद्ध नगर", "नोएडा"),
    "Ghaziabad": ("गाजियाबाद",),
    "Ghazipur": ("गाजीपुर",),
    "Gonda": ("गोंडा",),
    "Gorakhpur": ("गोरखपुर",),
    "Hamirpur": ("हमीरपुर",),
    "Hapur": ("हापुड़",),
    "Hardoi": ("हरदोई",),
    "Jalaun": ("orai", "जालौन", "उरई"),
    "Jaunpur": ("जौनपुर",),
    "Jhansi": ("झांसी",),
    "Kannauj": ("कन्नौज",),
    "Kanpur Dehat": ("कानपुर देहात",),
    "Kanpur Nagar": ("kanpur", "कानपुर नगर", "कानपुर"),
    "Kasganj": ("कासगंज",),
    "Kaushambi": ("कौशाम्बी", "कौशांबी"),
    "Kushinagar": ("कुशीनगर",),
    "Lakhimpur Kheri": ("lakhimpur", "kheri", "लखीमपुर खीरी", "लखीमपुर"),
    "Lalitpur": ("ललितपुर",),
    "Lucknow": ("लखनऊ",),
    "Maharajganj": ("mahrajganj", "महराजगंज", "महाराजगंज"),
    "Mahamaya Nagar": ("hathras", "हाथरस"),
    "Mahoba": ("महोबा",),
    "Mainpuri": ("मैनपुरी",),
    "Mathura": ("मथुरा",),
    "Mau": ("मऊ",),
    "Meerut": ("मेरठ",),
    "Mirzapur": ("मिर्जापुर",),
    "Moradabad": ("मुरादाबाद",),
    "Muzaffarnagar": ("मुजफ्फरनगर",),
    "Pilibhit": ("पीलीभीत",),
    "Pratapgarh": ("प्रतापगढ़",),
    "Rae Bareli": ("raebareli", "rae bareilly", "रायबरेली", "राय बरेली"),
    "Rampur": ("रामपुर",),
    "Saharanpur": ("सहारनपुर",),
    "Sambhal": ("संभल",),
    "Sant Kabir Nagar": ("santkabirnagar", "संत कबीर नगर"),
    "Sant Ravi Das Nagar(bhadohi)": ("bhadohi", "sant ravidas nagar", "sant ravi das nagar", "भदोही"),
    "Shahjahanpur": ("शाहजहांपुर",),
    "Shamli": ("शामली",),
    "Shrawasti": ("shravasti", "श्रावस्ती"),
    "Siddharth Nagar": ("siddharthnagar", "सिद्धार्थ नगर", "सिद्धार्थनगर"),
    "Sitapur": ("सीतापुर",),
    "Sonbhadra": ("सोनभद्र",),
    "Sultanpur": ("सुल्तानपुर",),
    "Unnao": ("उन्नाव",),
    "Varanasi": ("banaras", "benaras", "benares", "kashi", "वाराणसी", "बनारस", "काशी"),
}

# Aliases that are also everyday words ("basti" = settlement, "banda" = guy).
# They only count when an administrative cue sits next to them.
_CONTEXT_REQUIRED = {"basti", "बस्ती", "banda"}
_CONTEXT_WORDS = r"(?:district|distt|dist|zila|zilla|jila|jilla|janpad|block|tehsil|tahsil|जिला|जिले|जनपद|ब्लॉक|ब्लाक|तहसील)"


# The boundary GeoJSON (and therefore the database) still carries pre-rename names.
# Citizens and officers use the current ones, so anything shown to a person uses these.
CURRENT_NAMES = {
    "Allahabad": "Prayagraj",
    "Faizabad": "Ayodhya",
    "Mahamaya Nagar": "Hathras",
    "Sant Ravi Das Nagar(bhadohi)": "Bhadohi",
}


def display_name(district: Optional[str]) -> Optional[str]:
    """Current official name of a district stored under its GeoJSON name."""
    if district is None:
        return None
    return CURRENT_NAMES.get(district, district)


@dataclass(frozen=True)
class DistrictMatch:
    district: Optional[str]
    confidence: float
    via: str  # "district" | "block" | "locality" | "ambiguous" | "none"
    block: Optional[str] = None
    candidates: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict:
        return {
            "district": self.district,
            "display_name": display_name(self.district),
            "confidence": self.confidence,
            "via": self.via,
            "block": self.block,
            "candidates": list(self.candidates),
        }


def _strip_parenthetical(name: str) -> str:
    return re.sub(r"\(.*?\)", " ", name).strip()


@lru_cache(maxsize=16)
def _compile(
    district_names: tuple[str, ...], block_pairs: tuple[tuple[str, str], ...]
) -> list[tuple[re.Pattern[str], str, str, bool]]:
    """Return (pattern, kind, target, needs_context) sorted longest alias first."""
    entries: list[tuple[str, str, str]] = []
    for name in district_names:
        aliases = {normalise_text(_strip_parenthetical(name))}
        aliases.update(normalise_text(a) for a in DISTRICT_ALIASES.get(name, ()))
        entries.extend((alias, "district", name) for alias in aliases if alias)
    for block_name, district_name in block_pairs:
        alias = normalise_text(block_name).strip()
        if alias:
            entries.append((alias, "block", f"{block_name}\u0000{district_name}"))

    # Longest first so "kanpur dehat" wins over "kanpur" and "rae bareli" over "bareli".
    # Districts before blocks of equal length so a district claims a shared name ("Mau").
    entries.sort(key=lambda e: (-len(e[0]), e[1] != "district"))
    compiled = []
    for alias, kind, target in entries:
        compiled.append((re.compile(bounded_pattern(alias)), kind, target, alias in _CONTEXT_REQUIRED))
    return compiled


_SEP = "\u0000"  # joins block and district names inside one match target


@lru_cache(maxsize=16)
def _phonetic_index(
    district_names: tuple[str, ...], block_pairs: tuple[tuple[str, str], ...]
) -> list[tuple[tuple[str, ...], str, str]]:
    """(phonetic key sequence, kind, target) for names written in another script.

    Block names are stored in Latin only, so "चिनहट" would never match "Chinhat" by
    spelling. Matching on the script bridge's phonetic key closes that gap. Short keys
    are skipped because they collide with ordinary words.
    """

    def keys_of(name: str) -> tuple[str, ...]:
        words = TOKEN_RE.findall(normalise_text(_strip_parenthetical(name)))
        return tuple(phonetic_key(w) for w in words)

    entries: list[tuple[tuple[str, ...], str, str]] = []
    for name in district_names:
        # Spelling-based matching already checks context for ambiguous names.
        # A phonetic alias could otherwise match the same word without that check.
        if normalise_text(name) in _CONTEXT_REQUIRED:
            continue
        for alias in (name, *DISTRICT_ALIASES.get(name, ())):
            if normalise_text(alias) not in _CONTEXT_REQUIRED:
                entries.append((keys_of(alias), "district", name))
    for block_name, district_name in block_pairs:
        entries.append((keys_of(block_name), "block", f"{block_name}{_SEP}{district_name}"))
    usable = [e for e in entries if e[0] and all(e[0]) and len("".join(e[0])) >= 5]
    usable.sort(key=lambda e: (-len(e[0]), e[1] != "district"))
    return usable


def _phonetic_matches(
    norm: str, index: list[tuple[tuple[str, ...], str, str]]
) -> tuple[list[str], list[tuple[str, str]]]:
    keys = [phonetic_key(t) for t in TOKEN_RE.findall(norm)]
    used = [False] * len(keys)
    direct: list[str] = []
    via_block: list[tuple[str, str]] = []
    for seq, kind, target in index:
        n = len(seq)
        for i in range(len(keys) - n + 1):
            if any(used[i : i + n]) or tuple(keys[i : i + n]) != seq:
                continue
            for j in range(i, i + n):
                used[j] = True
            if kind == "district":
                if target not in direct:
                    direct.append(target)
            else:
                via_block.append(tuple(target.split(_SEP, 1)))  # type: ignore[arg-type]
    return direct, via_block


def _has_context(text: str, start: int, end: int) -> bool:
    window = text[max(0, start - 16) : min(len(text), end + 16)]
    return re.search(_CONTEXT_WORDS, window) is not None


@lru_cache(maxsize=1)
def _locality_index() -> list[tuple[re.Pattern[str], dict[str, set[str]]]]:
    index: dict[str, dict[str, set[str]]] = {kind: {} for kind in _LOCALITY_CUES}
    with _LOCALITY_FILE.open(encoding="utf-8", newline="") as source:
        for row in csv.DictReader(source, delimiter="\t"):
            alias = normalise_text(row["name"])
            # Sadar commonly means the district headquarters and is not unique in speech.
            if alias != "sadar":
                index[row["kind"]].setdefault(alias, set()).add(row["district"])

    patterns = []
    for kind, cues in _LOCALITY_CUES.items():
        targets = index[kind]
        targets.update({alias: targets[name] for alias, name in _LOCALITY_ALIASES[kind].items()})
        names = "|".join(re.escape(name) for name in sorted(targets, key=len, reverse=True))
        boundary_start, boundary_end = rf"(?<![{WORD_CHARS}])", rf"(?![{WORD_CHARS}])"
        pattern = re.compile(
            rf"{boundary_start}(?:{cues})\s+(?P<after>{names}){boundary_end}"
            rf"|{boundary_start}(?P<before>{names})\s+(?:{cues}){boundary_end}"
        )
        patterns.append((pattern, targets))
    return patterns


def _locality_districts(text: str, district_names: tuple[str, ...]) -> list[str]:
    if not _LOCALITY_MARKER.search(text):
        return []
    districts: set[str] = set()
    for pattern, targets in _locality_index():
        for match in pattern.finditer(text):
            districts.update(targets[match["after"] or match["before"]])
    return sorted(districts.intersection(district_names))


def detect_district(
    text: str,
    district_names: Iterable[str],
    blocks: Optional[Mapping[str, str]] = None,
) -> DistrictMatch:
    """Find the district a complaint refers to.

    ``district_names``: districts that exist in this deployment (DB names).
    ``blocks``: optional mapping block name -> district name.
    """
    norm = normalise_text(text)
    names = tuple(sorted(set(district_names)))
    block_pairs = tuple(sorted((blocks or {}).items()))
    claimed: list[tuple[int, int]] = []
    direct: list[str] = []
    via_block: list[tuple[str, str]] = []

    for pattern, kind, target, needs_context in _compile(names, block_pairs):
        for match in pattern.finditer(norm):
            start, end = match.span()
            if any(not (end <= s or start >= e) for s, e in claimed):
                continue
            if needs_context and not _has_context(norm, start, end):
                continue
            claimed.append((start, end))
            if kind == "district":
                if target not in direct:
                    direct.append(target)
            else:
                block_name, district_name = target.split("\u0000", 1)
                via_block.append((block_name, district_name))

    if not direct and not via_block:
        # Nothing matched by spelling: try the cross-script phonetic key (चिनहट -> Chinhat).
        direct, via_block = _phonetic_matches(norm, _phonetic_index(names, block_pairs))

    if len(direct) == 1:
        block = next((b for b, d in via_block if d == direct[0]), None)
        return DistrictMatch(direct[0], CONF_EXPLICIT, "district", block, (direct[0],))
    if len(direct) > 1:
        return DistrictMatch(direct[0], CONF_AMBIGUOUS, "ambiguous", None, tuple(direct))

    block_districts = list(dict.fromkeys(d for _, d in via_block))
    if len(block_districts) == 1:
        block = via_block[0][0]
        return DistrictMatch(block_districts[0], CONF_VIA_BLOCK, "block", block, tuple(block_districts))
    if len(block_districts) > 1:
        return DistrictMatch(
            block_districts[0], CONF_AMBIGUOUS, "ambiguous", None, tuple(block_districts)
        )
    localities = _locality_districts(norm, names)
    if len(localities) == 1:
        return DistrictMatch(localities[0], CONF_VIA_BLOCK, "locality", None, tuple(localities))
    if len(localities) > 1:
        return DistrictMatch(localities[0], CONF_AMBIGUOUS, "ambiguous", None, tuple(localities))
    return DistrictMatch(None, 0.0, "none")


def known_districts() -> list[str]:
    """Static district list for contexts without a database (unit tests, preview fallback)."""
    return sorted(DISTRICT_ALIASES.keys())
