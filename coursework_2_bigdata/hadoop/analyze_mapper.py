#!/usr/bin/env python3
"""Hadoop Streaming mapper for the shared text-analysis specification."""
import json
import os
import re
import sys
from pathlib import Path

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", re.UNICODE)


def main():
    lexicon_path = Path(os.environ.get("LEXICONS_PATH", "style_lexicons.json"))
    with lexicon_path.open(encoding="utf-8") as stream:
        lexicons = json.load(stream)

    singles = {}
    phrase_markers = set()
    for style, groups in lexicons["styles"].items():
        for term in groups.get("terms", []):
            term = term.casefold().replace("’", "'")
            if " " in term:
                phrase_markers.add((style, term))
            else:
                singles.setdefault(term, []).append((style, term))
        for phrase in groups.get("phrases", []):
            phrase_markers.add((style, phrase.casefold().replace("’", "'")))

    # Python's reference implementation applies str.count() to
    # " ".join(tokens). Reproduce its substring and non-overlapping
    # matching semantics while streaming the normalized token sequence.
    phrases_by_last_char = {}
    max_phrase_length = 0
    for style, marker in phrase_markers:
        if not marker:
            continue
        phrases_by_last_char.setdefault(marker[-1], []).append((style, marker))
        max_phrase_length = max(max_phrase_length, len(marker))

    phrase_counts = {}
    next_phrase_start = {}
    tail = ""
    char_position = 0
    token_index = 0
    history = []

    for line in sys.stdin:
        records = {}

        def add(kind, value, index):
            key = (kind, value)
            if key not in records:
                records[key] = [1, index]
            else:
                records[key][0] += 1
                records[key][1] = min(records[key][1], index)

        for match in TOKEN_RE.finditer(line):
            token = match.group(0).casefold().replace("’", "'")
            idx = token_index
            token_index += 1
            add("W", token, idx)

            history.append(token)
            if len(history) > 3:
                history.pop(0)
            if len(history) >= 2:
                add("N2", " ".join(history[-2:]), idx - 1)
            if len(history) >= 3:
                add("N3", " ".join(history[-3:]), idx - 2)

            for style, marker in singles.get(token, []):
                add("S|" + style, marker, -1)

            # The reference joins tokens with exactly one ASCII space.
            chunk = (" " if idx else "") + token
            for char in chunk:
                char_position += 1
                if not phrases_by_last_char:
                    continue
                candidates = phrases_by_last_char.get(char, [])
                if not candidates:
                    tail = (tail + char)[-max_phrase_length:]
                    continue
                probe = tail + char
                for style, marker in candidates:
                    if probe.endswith(marker):
                        start = char_position - len(marker)
                        state = (style, marker)
                        if start >= next_phrase_start.get(state, 0):
                            phrase_counts[state] = phrase_counts.get(state, 0) + 1
                            next_phrase_start[state] = start + len(marker)
                tail = probe[-max_phrase_length:]

        for (kind, value), (count, first_idx) in records.items():
            print("{}|{}\t{}\t{}".format(kind, value, count, first_idx))

    for (style, marker), count in phrase_counts.items():
        print("S|{}|{}\t{}\t-1".format(style, marker, count))

    print("META|token_count\t{}\t-1".format(token_index))


if __name__ == "__main__":
    main()
