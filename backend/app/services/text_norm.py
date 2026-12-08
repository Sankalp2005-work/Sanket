"""Script-aware text normalisation shared by the Sentinel model and the district gazetteer.

Python's ``\\w`` does not match Devanagari vowel signs (matras), so the default
scikit-learn token pattern shreds Hindi words ("पानी" -> "प", "न"). Everything here
uses explicit Unicode ranges instead.
"""

import re
import unicodedata

# Bracketed placeholders produced by the PII redactor / intake fallbacks, e.g. [NAME_REDACTED]
_BRACKET_RE = re.compile(r"\[[^\]]*\]")

# Latin words, Devanagari words (letters + matras, excluding danda U+0964/5 and digits U+0966-F),
# and Arabic-script (Urdu) words.
TOKEN_RE = re.compile(r"[a-z]+|[ऀ-ॣॱ-ॿ]+|[ؠ-يٱ-ۓ]+")

# Characters that count as "inside a word" for boundary checks.
WORD_CHARS = r"a-zऀ-ॣॱ-ॿ"


def normalise_text(text: str) -> str:
    """Lower-case, drop redaction placeholders and fold common Devanagari spelling variants.

    - NFC decomposes nukta letters (ज़ -> ज + ़); the nukta is then dropped so
      "ज़िला" and "जिला" compare equal.
    - Chandrabindu folds to anusvara so "बदायूँ" and "बदायूं" compare equal.
    """
    cleaned = _BRACKET_RE.sub(" ", text or "")
    cleaned = unicodedata.normalize("NFC", cleaned).lower()
    return cleaned.replace("़", "").replace("ँ", "ं")


def tokenize(text: str) -> list[str]:
    """Return normalised word tokens (length >= 2) in reading order."""
    return [tok for tok in TOKEN_RE.findall(normalise_text(text)) if len(tok) > 1]


# --------------------------------------------------------------------------- script bridge
# Citizens write the same word in Devanagari ("खतौनी") or in Latin Hinglish ("khatauni").
# ``phonetic_key`` maps both to one lossy phonetic spelling so a model trained on one
# script recognises the other. It is deliberately approximate: it only has to make
# common spellings collide, not produce a scholarly transliteration.

_DEV_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h",
}
_DEV_VOWELS = {
    "अ": "a", "आ": "a", "इ": "i", "ई": "i", "उ": "u", "ऊ": "u", "ऋ": "ri",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऑ": "o",
}
_DEV_MATRAS = {
    "ा": "a", "ि": "i", "ी": "i", "ु": "u", "ू": "u", "ृ": "ri",
    "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॉ": "o",
}
_VIRAMA = "्"
_NASALS = {"ं": "n", "ँ": "n"}

# Applied to both scripts after romanisation, longest pattern first.
_PHONETIC_FOLDS = (
    ("chh", "ch"), ("aa", "a"), ("ee", "i"), ("ii", "i"), ("oo", "u"), ("uu", "u"),
    ("ph", "f"), ("ou", "au"), ("w", "v"), ("z", "j"), ("q", "k"), ("x", "ks"),
)


def _romanise_devanagari(word: str) -> str:
    """Romanise one Devanagari word with simple schwa deletion.

    Each consonant carries an inherent 'a' unless a matra or virama follows. The
    inherent vowel is dropped at the end of the word and in the middle when it sits
    between two vowel-bearing syllables (बिजली -> bijli, not bijali).
    """
    units: list[list[str]] = []  # [consonant_or_vowel, vowel, inherent?, nasal]
    for ch in word:
        if ch in _DEV_CONSONANTS:
            units.append([_DEV_CONSONANTS[ch], "a", "inherent", ""])
        elif ch in _DEV_VOWELS:
            units.append(["", _DEV_VOWELS[ch], "", ""])
        elif ch in _DEV_MATRAS and units:
            units[-1][1], units[-1][2] = _DEV_MATRAS[ch], ""
        elif ch == _VIRAMA and units:
            units[-1][1], units[-1][2] = "", ""
        elif ch in _NASALS and units:
            units[-1][3] = "n"
        elif ch == "ः" and units:
            units[-1][3] = "h"
    if not units:
        return ""
    last = units[-1]
    if last[2] and len(units) > 1 and not last[3]:
        last[1] = ""
    for i in range(1, len(units) - 1):
        cur, prev, nxt = units[i], units[i - 1], units[i + 1]
        if cur[2] and not cur[3] and prev[1] and nxt[0] and nxt[1]:
            cur[1] = ""
    return "".join(c + v + n for c, v, _, n in units)


def phonetic_key(token: str) -> str:
    """Script-neutral phonetic spelling of one normalised token ("" for other scripts)."""
    if not token:
        return ""
    if token.isascii():
        key = token
    elif "ऀ" <= token[0] <= "ॿ":
        key = _romanise_devanagari(token)
    else:
        return ""
    for src, dst in _PHONETIC_FOLDS:
        key = key.replace(src, dst)
    # Latin 'c' is 'k' unless it starts 'ch' (doctor / डॉक्टर).
    key = re.sub(r"c(?!h)", "k", key)
    # Collapse doubled letters (paani/pani, kachra/kachchra after folding).
    return re.sub(r"(.)\1+", r"\1", key)


def consonant_skeleton(key: str) -> str:
    """Consonants of a phonetic key, for loanwords whose vowels drift between scripts.

    transformer / ट्रांसफार्मर -> trnsfrmr, handpump / हैंडपंप -> hndpnp. Returns ""
    when fewer than three consonants remain, because short skeletons collide too often.
    """
    if not key:
        return ""
    skel = key[0] + re.sub(r"[aeiouy]", "", key[1:])
    skel = skel.replace("sh", "s").replace("mp", "np").replace("mb", "nb")
    skel = re.sub(r"(.)\1+", r"\1", skel)
    return skel if len(re.sub(r"[aeiou]", "", skel)) >= 3 else ""


def bounded_pattern(phrase: str, prefix_ok: bool = False) -> str:
    """Regex for ``phrase`` that cannot start or end inside another word.

    ``prefix_ok`` lets the phrase match the start of a longer word, used for Hindi
    stems whose inflected forms add suffixes (टूट -> टूटा / टूटी).
    """
    body = re.escape(normalise_text(phrase).strip())
    left = rf"(?<![{WORD_CHARS}])"
    right = "" if prefix_ok else rf"(?![{WORD_CHARS}])"
    return f"{left}{body}{right}"
