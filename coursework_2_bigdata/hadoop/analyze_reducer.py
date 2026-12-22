#!/usr/bin/env python3
"""Hadoop Streaming reducer producing the Python reference JSON schema."""
import argparse, heapq, json, sys
from collections import defaultdict

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-k", type=int, default=30)
    args = parser.parse_args()
    if args.top_k < 1:
        raise SystemExit("--top-k must be >= 1")

    with open("style_lexicons.json", encoding="utf-8") as stream:
        lexicons = json.load(stream)
    top = {"W": [], "N2": [], "N3": []}
    unique_words = token_count = 0
    style_counts = {style: {} for style in lexicons["styles"]}
    current_key, current_count, current_first = None, 0, None
    phrase_last_end = {}

    def keep_top(kind, value, count, first_idx):
        heap = top[kind]
        item = (count, -first_idx, value)
        if len(heap) < args.top_k:
            heapq.heappush(heap, item)
        elif item > heap[0]:
            heapq.heapreplace(heap, item)

    def consume(key, count, first_idx):
        nonlocal unique_words, token_count
        if key == "META|token_count":
            token_count += count
        elif key.startswith("W|"):
            unique_words += 1
            keep_top("W", key[2:], count, first_idx)
        elif key.startswith("N2|"):
            keep_top("N2", key[3:], count, first_idx)
        elif key.startswith("N3|"):
            keep_top("N3", key[3:], count, first_idx)
        elif key.startswith("S|"):
            _, style, marker = key.split("|", 2)
            style_counts[style][marker] = count
        elif key.startswith("P|"):
            _, style, marker, offset_text = key.split("|", 3)
            offset = int(offset_text)
            state = (style, marker)
            last_end = phrase_last_end.get(state, 0)
            if offset >= last_end:
                style_counts[style][marker] = style_counts[style].get(marker, 0) + count
                phrase_last_end[state] = offset + len(marker)

    for line in sys.stdin:
        line = line.rstrip("\n")
        if not line:
            continue
        key, count_text, first_text = line.split("\t", 2)
        count, first_idx = int(count_text), int(first_text)
        if key == current_key:
            current_count += count
            if first_idx >= 0 and (current_first is None or first_idx < current_first):
                current_first = first_idx
        else:
            if current_key is not None:
                consume(current_key, current_count, current_first if current_first is not None else -1)
            current_key, current_count, current_first = key, count, first_idx

    if current_key is not None:
        consume(current_key, current_count, current_first if current_first is not None else -1)

    def render_top(kind):
        return [[value, count] for count, neg_first, value in
                sorted(top[kind], key=lambda item: (-item[0], -item[1]))]

    words = render_top("W")
    scores, evidence = {}, {}
    for style, matches in style_counts.items():
        scores[style] = round(sum(matches.values()) * 1000 / max(token_count, 1), 4)
        evidence[style] = dict(sorted(matches.items(), key=lambda item: (-item[1], item[0])))

    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    label = "undetermined"
    decision = lexicons.get("decision", {})
    minimum = decision.get("minimum_matches_per_1000_tokens", 0.5)
    margin = decision.get("minimum_lead_per_1000_tokens", 0.25)
    if ranked and ranked[0][1] >= minimum:
        second = ranked[1][1] if len(ranked) > 1 else 0
        if ranked[0][1] - second >= margin:
            label = ranked[0][0]

    result = {
        "token_count": token_count,
        "unique_words": unique_words,
        "word_frequencies": words,
        "ngrams": {"1": words, "2": render_top("N2"), "3": render_top("N3")},
        "style": {
            "label": label,
            "scores_per_1000_tokens": scores,
            "matched_markers": evidence
        }
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
