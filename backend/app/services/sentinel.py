"""SANKET Sentinel: an offline, explainable, calibrated second model.

Why it exists
-------------
1. **Resilience.** The LLM is a network dependency. When it is unreachable, Sentinel
   classifies locally (a few ms, no API key, no data leaves the server) and the same
   confidence gate decides between auto-routing and human review.
2. **Dual-key verification.** When the LLM does answer, Sentinel is an independent
   second opinion. If Sentinel confidently prefers a *different* department, the
   department confidence is capped at the probability Sentinel gives the LLM's choice,
   so no single model can auto-route a grievance on its own.
3. **Explainability.** Word-occlusion attributions show officers which words drove
   the department decision ("handpump 46 %, पानी 21 %").

Model
-----
TF-IDF over word unigrams, word bigrams, character 3-4-grams and cross-script civic
concept tokens -> multinomial logistic regression over (department, category) labels.
Department probability is the marginal over its categories. Logits are divided by a
temperature fitted on out-of-fold predictions (minimum NLL), so the probabilities are
calibrated against held-out examples, not just the training fit.

Training data comes from the domain adapter YAML (``examples:`` per category). A new
department becomes classifiable with zero code changes, the same promise the taxonomy
already makes.
"""

from __future__ import annotations

import hashlib
import re
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import KFold

from app.services.embedder import _CONCEPT_SYNONYMS
from app.services.text_norm import (
    TOKEN_RE,
    bounded_pattern,
    consonant_skeleton,
    normalise_text,
    phonetic_key,
)

SENTINEL_VERSION = "sanket-sentinel-v1"
LABEL_SEP = "||"

# Sentinel only vetoes the LLM when it is itself at least this sure of a different department.
VETO_MIN_CONFIDENCE = 0.50

_REGULARISATION_C = 8.0
_CV_FOLDS = 5
_TEMPERATURE_GRID = np.exp(np.linspace(np.log(0.05), np.log(5.0), 61))

_STOPWORDS = frozenset(
    {
        # English
        "the", "is", "are", "was", "were", "be", "been", "of", "in", "on", "at", "to", "for",
        "from", "and", "or", "by", "with", "it", "this", "that", "our", "my", "we", "me", "you",
        "please", "sir", "madam", "since", "there", "here", "has", "have", "had", "very", "also",
        "an", "its", "us", "am", "do", "does", "being",
        # Hinglish / Awadhi / Bhojpuri (Latin script)
        "hai", "hain", "ho", "tha", "thi", "ka", "ki", "ke", "ko", "se", "me", "mein", "par",
        "pe", "aur", "ya", "bhi", "hi", "kya", "koi", "ek", "yeh", "ye", "woh", "wo", "hamare",
        "hamara", "hamari", "humare", "mera", "meri", "mere", "kripya", "krpya", "sahab",
        "sahib", "ji", "bhaiya", "hamar", "ba", "rahi", "raha", "rahe", "gaya", "gayi", "gaye",
        "kar", "karo", "karein", "diya", "liya", "ma", "cm",
        # Hindi (Devanagari)
        "है", "हैं", "था", "थी", "थे", "का", "की", "के", "को", "से", "में", "पर", "और", "या",
        "भी", "ही", "तो", "क्या", "कोई", "एक", "यह", "ये", "वह", "वो", "इस", "उस", "हमारे",
        "हमारा", "हमारी", "मेरा", "मेरी", "मेरे", "कृपया", "जी", "साहब", "रहा", "रही", "रहे",
        "गया", "गई", "गए", "कर", "दिया", "लिया", "बा", "हमार", "मा",
        # Department-neutral words. Negation, time, and generic administrative vocabulary
        # appear in complaints to every department; left in, a small example set lets
        # them pose as department signals ("nahi" -> water, "सरकारी" -> school).
        "nahi", "nahin", "naahi", "nai", "na", "not", "no", "नहीं", "नही", "नाही", "नाहीं", "ना",
        "sarkari", "government", "govt", "vibhag", "department", "adhikari", "officer",
        "officers", "karyavahi", "karwai", "action", "shikayat", "complaint", "samasya",
        "problem", "issue", "request", "nivedan", "prarthna", "turant", "jaldi", "urgent",
        "hetu", "tvarit", "log", "people", "gaon", "village", "din", "days", "day", "mahine",
        "mahina", "month", "months", "saal", "year", "years", "hafte", "week", "weeks", "kal",
        "aaj", "roz", "abhi", "bahut", "kai", "sab", "koi", "kuch", "lekin", "magar", "jab",
        "tab", "fir", "phir", "bhai", "karein", "kare", "karen", "karne", "karte", "karta",
        "kiya", "kiye", "hota", "hoti", "hote", "hua", "hui", "hue", "rakha", "diye", "dete",
        "sarkari", "सरकारी", "विभाग", "अधिकारी", "कार्रवाई", "कार्यवाही", "शिकायत", "समस्या",
        "निवेदन", "प्रार्थना", "तुरंत", "जल्दी", "हेतु", "त्वरित", "लोग", "गांव", "दिन",
        "महीने", "महीना", "साल", "हफ्ते", "कल", "आज", "रोज", "अभी", "बहुत", "कई", "सब",
        "कुछ", "लेकिन", "जब", "तब", "फिर", "करें", "करे", "करने", "करते", "किया", "किए",
        "होता", "होती", "होते", "हुआ", "हुई", "हुए", "रखा", "दिए", "देते",
        # Bhojpuri / Awadhi auxiliaries (both scripts via the phonetic key below)
        "गइल", "गईल", "भइल", "रहल", "बाटे", "बाड़े", "बाडे", "होत", "करत", "लिहे", "देत",
        "गवा", "हय", "हवे", "रहिन", "रहे", "होई", "जात", "जाला", "बाय", "अहै", "रहा",
    }
)
# Matching on the phonetic key makes one entry cover both scripts (nahi / नहीं).
_STOP_KEYS = frozenset(k for k in (phonetic_key(normalise_text(w)) for w in _STOPWORDS) if k)


def _compile_concepts() -> list[tuple[str, re.Pattern[str]]]:
    """Cross-script concept detectors reused from the embedder's civic synonym map.

    "handpump", "हैंडपंप" and "चापाकल" all emit ``k:concept_handpump``, which lets a
    model trained mostly on one script recognise the other.
    """
    compiled = []
    for concept, synonyms in _CONCEPT_SYNONYMS.items():
        parts = []
        for syn in synonyms:
            norm = normalise_text(syn).strip()
            if not norm:
                continue
            is_latin = norm.isascii()
            # Hindi stems may take suffixes (टूट -> टूटा); Latin words must match whole.
            parts.append(bounded_pattern(norm, prefix_ok=not is_latin))
        if parts:
            compiled.append((concept, re.compile("|".join(parts))))
    return compiled


_CONCEPTS = _compile_concepts()


def content_tokens(text: str) -> list[str]:
    """Normalised, stop-word-free tokens of length >= 2, in reading order."""
    return [
        tok
        for tok in TOKEN_RE.findall(normalise_text(text))
        if len(tok) > 1 and tok not in _STOPWORDS and phonetic_key(tok) not in _STOP_KEYS
    ]


def analyse(text: str) -> list[str]:
    """Feature extractor handed to TfidfVectorizer (analyzer=callable).

    w: word as written      b: word pair (phonetic)       k: cross-script civic concept
    p: phonetic word        s: consonant skeleton         c: char 3-4-grams of the phonetic word

    p:, s:, b: and c: are computed on the script-neutral phonetic key, so "खतौनी" and
    "khatauni" share features even when only one spelling appears in training.
    """
    norm = normalise_text(text)
    tokens = content_tokens(norm)
    feats = [f"w:{t}" for t in tokens]
    keys = [phonetic_key(t) or t for t in tokens]
    feats.extend(f"p:{k}" for k in keys)
    feats.extend(f"b:{a}_{b}" for a, b in zip(keys, keys[1:]))
    for key in keys:
        skel = consonant_skeleton(key)
        if skel:
            feats.append(f"s:{skel}")
        padded = f"<{key}>"
        for n in (3, 4):
            feats.extend(f"c:{padded[i:i + n]}" for i in range(len(padded) - n + 1))
    feats.extend(f"k:{concept}" for concept, pattern in _CONCEPTS if pattern.search(norm))
    return feats


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def _decision(clf: LogisticRegression, X) -> np.ndarray:
    dec = clf.decision_function(X)
    if dec.ndim == 1:  # binary problem: logit of classes_[1]
        dec = np.column_stack([np.zeros_like(dec), dec])
    return dec


def _fit(docs: Sequence[str], labels: Sequence[str]) -> tuple[TfidfVectorizer, LogisticRegression]:
    vectorizer = TfidfVectorizer(analyzer=analyse, sublinear_tf=True)
    X = vectorizer.fit_transform(docs)
    clf = LogisticRegression(C=_REGULARISATION_C, max_iter=5000)
    clf.fit(X, labels)
    return vectorizer, clf


@dataclass(frozen=True)
class DepartmentSpec:
    code: str
    name: str
    categories: tuple[str, ...]
    examples: tuple[tuple[str, str], ...] = ()  # (category, example text)


@dataclass(frozen=True)
class Evidence:
    token: str
    weight: float  # share of the log-odds evidence for the department (negative = against)

    def as_dict(self) -> dict:
        return {"token": self.token, "weight": self.weight}


@dataclass
class SentinelPrediction:
    department: Optional[str]
    department_confidence: float
    category: Optional[str]
    category_confidence: float
    ranking: list[tuple[str, float]]
    evidence: list[Evidence] = field(default_factory=list)
    informative: bool = True
    model_version: str = SENTINEL_VERSION
    latency_ms: float = 0.0

    def probability_of(self, department_code: str) -> float:
        for code, prob in self.ranking:
            if code == department_code:
                return prob
        return 0.0

    def top_k(self, k: int = 3) -> list[str]:
        return [code for code, _ in self.ranking[:k]]


class SentinelModel:
    """A trained Sentinel for one domain adapter. Immutable after construction."""

    def __init__(self, domain_name: str, specs: Sequence[DepartmentSpec]) -> None:
        if not specs:
            raise ValueError("Sentinel needs at least one department")
        t0 = time.perf_counter()
        self.domain_name = domain_name
        self.department_codes = [s.code for s in specs]
        self.department_names = {s.code: s.name for s in specs}

        docs, labels, is_example = _training_corpus(specs)
        if len(set(labels)) < 2:
            raise ValueError("Sentinel needs at least two categories across the domain's departments")
        self.dept_of_label = {lbl: lbl.split(LABEL_SEP, 1)[0] for lbl in set(labels)}
        self.vectorizer, self.classifier = _fit(docs, labels)
        self.labels = [str(c) for c in self.classifier.classes_]
        self._agg = _aggregation_matrix(self.labels, self.dept_of_label, self.department_codes)
        self._signal_vocab = frozenset(
            f for f in self.vectorizer.vocabulary_ if f.startswith(("w:", "p:", "k:"))
        )
        self.temperature, self.cv_accuracy, self.cv_nll = _fit_temperature(
            docs, labels, is_example, self.dept_of_label, self.department_codes
        )
        self.train_examples = int(sum(is_example))
        self.train_documents = len(docs)
        self.trained_at = datetime.now(timezone.utc)
        self.train_ms = round((time.perf_counter() - t0) * 1000.0, 1)

    # ------------------------------------------------------------------ inference
    def _dept_probs(self, texts: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
        """Return (label probabilities, department probabilities), both temperature-scaled."""
        X = self.vectorizer.transform(texts)
        label_p = _softmax(_decision(self.classifier, X) / self.temperature)
        return label_p, label_p @ self._agg

    def has_signal(self, text: str) -> bool:
        """True when the text shares a word (in either script) or a concept with the training data."""
        return any(f in self._signal_vocab for f in analyse(text) if f[0] in "wpk")

    def predict(self, text: str, explain: bool = True) -> SentinelPrediction:
        t0 = time.perf_counter()
        informative = self.has_signal(text)
        label_p, dept_p = self._dept_probs([text])
        label_p, dept_p = label_p[0], dept_p[0]

        order = np.argsort(-dept_p)
        ranking = [(self.department_codes[i], round(float(dept_p[i]), 4)) for i in order]
        top_idx = int(order[0])
        top_code = self.department_codes[top_idx]
        top_prob = float(dept_p[top_idx])

        category, category_conf = None, 0.0
        if top_prob > 0:
            best_label, best_p = None, -1.0
            for i, lbl in enumerate(self.labels):
                if self.dept_of_label[lbl] == top_code and label_p[i] > best_p:
                    best_label, best_p = lbl, float(label_p[i])
            if best_label is not None:
                category = best_label.split(LABEL_SEP, 1)[1]
                category_conf = round(best_p / top_prob, 4)

        evidence = self._explain(text, top_idx, top_prob) if (explain and informative) else []
        return SentinelPrediction(
            department=top_code if informative else None,
            department_confidence=round(top_prob, 4) if informative else 0.0,
            category=category if informative else None,
            category_confidence=category_conf if informative else 0.0,
            ranking=ranking,
            evidence=evidence,
            informative=informative,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )

    def _explain(self, text: str, dept_idx: int, base_prob: float, top_k: int = 6) -> list[Evidence]:
        """Leave-one-word-out attribution, reported as each word's share of the evidence.

        For every content word we remove it (which also removes the concepts it triggered)
        and measure the drop in the department's log-odds. Log-odds stay informative even
        when the probability is saturated near 1. Positive drops are normalised to sum to 1,
        so a weight of 0.46 reads "46 % of the evidence for this department". Words that
        argue *against* it get negative weights on the same scale.
        """
        norm = normalise_text(text)
        words = list(dict.fromkeys(content_tokens(norm)))[:40]
        if not words:
            return []
        variants = [re.sub(bounded_pattern(w), " ", norm) for w in words]
        _, dept_p = self._dept_probs(variants)
        drops = _logit(np.array([base_prob]))[0] - _logit(dept_p[:, dept_idx])
        positive_total = float(drops[drops > 0].sum())
        if positive_total <= 1e-9:
            return []
        shares = drops / positive_total
        scored = sorted(zip(words, shares), key=lambda item: -item[1])
        supporting = [Evidence(w, round(float(s), 4)) for w, s in scored if s >= 0.03][:top_k]
        opposing = [Evidence(w, round(float(s), 4)) for w, s in reversed(scored) if s <= -0.03][:2]
        return supporting + opposing

    def card(self) -> dict:
        return {
            "model_version": SENTINEL_VERSION,
            "domain": self.domain_name,
            "algorithm": "TF-IDF (word, phonetic word and bigram across scripts, consonant skeleton, char 3-4-gram, civic concepts) "
            "+ multinomial logistic regression + temperature scaling",
            "departments": len(self.department_codes),
            "labels": len(self.labels),
            "train_examples": self.train_examples,
            "train_documents": self.train_documents,
            "temperature": round(float(self.temperature), 4),
            "cv_department_accuracy": None if self.cv_accuracy is None else round(self.cv_accuracy, 4),
            "cv_nll": None if self.cv_nll is None else round(self.cv_nll, 4),
            "veto_min_confidence": VETO_MIN_CONFIDENCE,
            "trained_at": self.trained_at.isoformat(),
            "train_ms": self.train_ms,
        }


def _training_corpus(specs: Sequence[DepartmentSpec]) -> tuple[list[str], list[str], list[bool]]:
    """Examples from the YAML plus one weak document per category (its own label text)."""
    docs: list[str] = []
    labels: list[str] = []
    is_example: list[bool] = []
    for spec in specs:
        for cat in spec.categories:
            docs.append(f"{cat} {spec.name}")
            labels.append(f"{spec.code}{LABEL_SEP}{cat}")
            is_example.append(False)
        for cat, text in spec.examples:
            docs.append(text)
            labels.append(f"{spec.code}{LABEL_SEP}{cat}")
            is_example.append(True)
    return docs, labels, is_example


def _aggregation_matrix(labels: Sequence[str], dept_of_label: dict[str, str], codes: Sequence[str]) -> np.ndarray:
    agg = np.zeros((len(labels), len(codes)))
    col = {code: j for j, code in enumerate(codes)}
    for i, lbl in enumerate(labels):
        agg[i, col[dept_of_label[lbl]]] = 1.0
    return agg


def _fit_temperature(
    docs: Sequence[str],
    labels: Sequence[str],
    is_example: Sequence[bool],
    dept_of_label: dict[str, str],
    codes: Sequence[str],
) -> tuple[float, Optional[float], Optional[float]]:
    """Fit a softmax temperature on out-of-fold logits of the real examples.

    Returns (temperature, cross-validated department accuracy, cross-validated NLL).
    Falls back to T=1 when there are too few examples to cross-validate.
    """
    example_rows = np.flatnonzero(np.asarray(is_example))
    if len(example_rows) < 2 * _CV_FOLDS:
        return 1.0, None, None

    all_labels = sorted(set(labels))
    label_col = {lbl: i for i, lbl in enumerate(all_labels)}
    logits = np.full((len(docs), len(all_labels)), -1e4)
    folds = KFold(n_splits=_CV_FOLDS, shuffle=True, random_state=13)
    for train_idx, test_idx in folds.split(np.arange(len(docs))):
        train_labels = [labels[i] for i in train_idx]
        if len(set(train_labels)) < 2:
            continue
        vec, clf = _fit([docs[i] for i in train_idx], train_labels)
        dec = _decision(clf, vec.transform([docs[i] for i in test_idx]))
        cols = [label_col[str(c)] for c in clf.classes_]
        logits[np.ix_(test_idx, cols)] = dec

    agg = _aggregation_matrix(all_labels, dept_of_label, codes)
    code_idx = {code: j for j, code in enumerate(codes)}
    truth = np.array([code_idx[dept_of_label[labels[i]]] for i in example_rows])
    z = logits[example_rows]

    best_t, best_nll, best_p = 1.0, float("inf"), None
    for t in _TEMPERATURE_GRID:
        p = _softmax(z / t) @ agg
        nll = float(-np.mean(np.log(p[np.arange(len(truth)), truth] + 1e-12)))
        if nll < best_nll:
            best_t, best_nll, best_p = float(t), nll, p
    accuracy = float(np.mean(np.argmax(best_p, axis=1) == truth)) if best_p is not None else None
    return best_t, accuracy, best_nll


# ---------------------------------------------------------------------- registry
_MODELS: dict[str, SentinelModel] = {}
_LOCK = threading.Lock()


def _fingerprint(domain_name: str, specs: Sequence[DepartmentSpec]) -> str:
    h = hashlib.sha256(f"{SENTINEL_VERSION}|{domain_name}".encode("utf-8"))
    for spec in specs:
        h.update(repr((spec.code, spec.name, spec.categories, spec.examples)).encode("utf-8"))
    return h.hexdigest()[:24]


def get_sentinel(domain_name: str, specs: Sequence[DepartmentSpec]) -> SentinelModel:
    """Return a cached model for these specs, training it on first use (~1 s)."""
    key = _fingerprint(domain_name, specs)
    model = _MODELS.get(key)
    if model is not None:
        return model
    with _LOCK:
        model = _MODELS.get(key)
        if model is None:
            model = SentinelModel(domain_name, specs)
            if len(_MODELS) >= 8:
                _MODELS.pop(next(iter(_MODELS)))
            _MODELS[key] = model
    return model


def specs_from_domain(parsed) -> list[DepartmentSpec]:
    """Build specs from a validated DomainYamlSchema.

    Older stored YAML may predate ``examples:``. In that case examples are read from the
    file of the same name in config/domains so existing databases benefit without a re-seed.
    """
    from app.services.domain_loader import DOMAINS_DIR, parse_and_validate_domain_yaml

    examples_by_code = {d.code: d.examples for d in parsed.departments}
    if not any(examples_by_code.values()):
        disk_path = Path(DOMAINS_DIR) / f"{parsed.domain_name}.yaml"
        if disk_path.exists():
            try:
                disk = parse_and_validate_domain_yaml(disk_path.read_text(encoding="utf-8"))
                if disk.domain_name == parsed.domain_name:
                    examples_by_code = {d.code: d.examples for d in disk.departments}
            except ValueError:
                pass

    specs = []
    for dept in parsed.departments:
        pairs = tuple(
            (cat, text)
            for cat, texts in (examples_by_code.get(dept.code) or {}).items()
            if cat in dept.categories
            for text in texts
        )
        specs.append(DepartmentSpec(dept.code, dept.name, tuple(dept.categories), pairs))
    return specs


def sentinel_for_domain(parsed) -> SentinelModel:
    return get_sentinel(parsed.domain_name, specs_from_domain(parsed))
