#!/usr/bin/env python3
"""Shared, deterministic text-analysis functions used as the Python reference."""
from __future__ import annotations
import json
import re
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", re.UNICODE)

def tokenize(text: str) -> list[str]:
    return [m.group(0).casefold().replace("’", "'") for m in TOKEN_RE.finditer(text)]

def count_ngrams(tokens: list[str], n: int) -> Counter[str]:
    if n < 1:
        raise ValueError("n must be >= 1")
    return Counter(" ".join(tokens[i:i+n]) for i in range(len(tokens)-n+1))

def load_lexicons(path: str | Path) -> dict:
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)

def score_styles(tokens: list[str], lexicons: dict) -> dict:
    """Dictionary baseline: marker matches per 1,000 tokens, not ML classification."""
    joined = " ".join(tokens)
    token_counts = Counter(tokens)
    total = max(len(tokens), 1)
    scores, evidence = {}, {}
    for style, groups in lexicons["styles"].items():
        matches = {}
        for term in groups.get("terms", []):
            term = term.casefold()
            count = token_counts[term] if " " not in term else joined.count(term)
            if count:
                matches[term] = count
        for phrase in groups.get("phrases", []):
            phrase = phrase.casefold()
            count = joined.count(phrase)
            if count:
                matches[phrase] = count
        scores[style] = round(sum(matches.values()) * 1000 / total, 4)
        evidence[style] = dict(sorted(matches.items(), key=lambda item: (-item[1], item[0])))
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    decision = lexicons.get("decision", {})
    threshold = decision.get("minimum_matches_per_1000_tokens", 0.5)
    margin = decision.get("minimum_lead_per_1000_tokens", 0.25)
    label = "undetermined"
    if ranked and ranked[0][1] >= threshold:
        second = ranked[1][1] if len(ranked) > 1 else 0
        if ranked[0][1] - second >= margin:
            label = ranked[0][0]
    return {"label": label, "scores_per_1000_tokens": scores, "matched_markers": evidence}

def analyze_text(text: str, lexicons: dict, top_k: int = 30) -> dict:
    tokens = tokenize(text)
    frequencies = Counter(tokens)
    return {
        "token_count": len(tokens),
        "unique_words": len(frequencies),
        "word_frequencies": frequencies.most_common(top_k),
        "ngrams": {str(n): count_ngrams(tokens, n).most_common(top_k) for n in (1, 2, 3)},
        "style": score_styles(tokens, lexicons),
    }

def analyze_file(input_path: str | Path, lexicon_path: str | Path, top_k: int = 30) -> tuple[dict, int]:
    raw = Path(input_path).read_bytes()
    result = analyze_text(raw.decode("utf-8-sig"), load_lexicons(lexicon_path), top_k)
    result["input_bytes"] = len(raw)
    return result, len(raw)
