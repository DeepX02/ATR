"""Local keyword-based ticket classifier.

No external AI, no paid APIs. Plain Python dictionary matching against
category keywords. The algorithm follows the spec in docs/ARCHITECTURE.md §4.1.

Scoring:
  - multi-word phrase match: +3 per category
  - single keyword match: +2 per category
  - TOP_SCORE_MIN = 2
  - MARGIN_MIN = 1 (top two categories must not tie, and top must meet minimum)

This module is deliberately self-contained: it does NOT import from the
Flask app package. All data (category name/description lists) is passed
in as arguments so it can be used safely during app creation and testing.
"""

import re
from typing import Any, Dict, List, Set

TOP_SCORE_MIN = 2
MARGIN_MIN = 1


def _normalise(text: str) -> str:
    """Lowercase, collapse whitespace, strip punctuation, return clean string."""
    if not text:
        return ""
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def build_keyword_dict(categories: List[Dict[str, str]]) -> Dict[str, Dict[str, int]]:
    """Build a keyword dict from a list of category dicts.

    Each category dict must have ``name`` and ``description`` keys.
    Returns a dict mapping category name -> {term: weight}.
    """
    result: Dict[str, Dict[str, int]] = {}
    for cat in categories:
        name = cat["name"]
        desc = cat.get("description", "")
        terms: Dict[str, int] = {}

        # Tokenise name and description
        name_tokens = _normalise(name).split()
        desc_tokens = _normalise(desc).split()

        # Single keywords from name: weight 2
        for token in name_tokens:
            terms[token] = terms.get(token, 0) + 2

        # Phrases (bigrams) from description: weight 3
        for i in range(len(desc_tokens) - 1):
            phrase = f"{desc_tokens[i]} {desc_tokens[i + 1]}"
            terms[phrase] = terms.get(phrase, 0) + 3

        # Bigrams from name: weight 3
        for i in range(len(name_tokens) - 1):
            phrase = f"{name_tokens[i]} {name_tokens[i + 1]}"
            terms[phrase] = terms.get(phrase, 0) + 3

        result[name] = terms
    return result


def classify(
    text: str,
    keyword_dict: Dict[str, Dict[str, int]],
) -> Dict[str, Any]:
    """Classify ``text`` using the given ``keyword_dict``.

    Returns a dict with keys: category, score, matches, reason, ambiguous.
    """
    normalized = _normalise(text)
    if not normalized:
        return {"category": None, "score": 0, "matches": [], "reason": "Empty text.", "ambiguous": False}

    # Accumulate scores per category
    cat_scores: Dict[str, int] = {}
    cat_matches: Dict[str, List[str]] = {}

    for cat_name, terms in keyword_dict.items():
        score = 0
        matches: List[str] = []
        for term, weight in terms.items():
            if term in normalized:
                score += weight
                matches.append(term.title())

        if score > 0:
            cat_scores[cat_name] = score
            cat_matches[cat_name] = matches

    if not cat_scores:
        return {"category": None, "score": 0, "matches": [], "reason": "No category keywords matched.", "ambiguous": False}

    # Sort by score desc, then name asc for deterministic tie-breaking
    sorted_cats = sorted(cat_scores.items(), key=lambda item: (-item[1], item[0]))

    top_cat, top_score = sorted_cats[0]
    top_matches = cat_matches.get(top_cat, [])

    if top_score < TOP_SCORE_MIN:
        return {"category": None, "score": 0, "matches": [], "reason": "No category keywords met the minimum score.", "ambiguous": False}

    # If top two categories tie -> ambiguous -> Unclassified
    if len(sorted_cats) >= 2 and sorted_cats[0][1] == sorted_cats[1][1]:
        return {
            "category": None,
            "score": top_score,
            "matches": top_matches,
            "reason": "Ambiguous: multiple categories matched equally.",
            "ambiguous": True,
        }

    # Select top category
    reason_parts: List[str] = []
    if top_matches:
        reason_parts.append("Matched keywords: " + ", ".join(top_matches[:5]))
    if not reason_parts:
        reason_parts.append("Matched category: " + top_cat)

    reason = " ".join(reason_parts)

    return {
        "category": top_cat,
        "score": top_score,
        "matches": top_matches,
        "reason": reason,
        "ambiguous": False,
    }