#!/usr/bin/env python3
"""Hadoop Streaming mapper for the shared text-analysis specification."""
from __future__ import annotations
import json, os, re, sys
from collections import deque
from pathlib import Path

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", re.UNICODE)

def main():
    lexicon_path = Path(os.environ.get("LEXICONS_PATH", "style_lexicons.json"))
    with lexicon_path.open(encoding="utf-8") as stream:
        lexicons = json.load(stream)

    singles, phrases = {}, []
    for style, groups in lexicons["styles"].items():
        for term in groups.get("terms", []):
            term = term.casefold().replace("’", "'")
            if " " in term:
                phrases.append((style, term, tuple(term.split())))
            else:
                singles.setdefault(term, []).append((style, term))
        for phrase in groups.get("phrases", []):
            phrase = phrase.casefold().replace("’", "'")
            phrases.append((style, phrase, tuple(phrase.split())))

    phrases_by_last = {}
    for item in phrases:
        phrases_by_last.setdefault(item[2][-1], []).append(item)

    history = deque(maxlen=max([3] + [len(p[2]) for p in phrases]))
    next_start = {}
    token_index = 0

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
            recent = tuple(history)
            if len(recent) >= 2:
                add("N2", " ".join(recent[-2:]), idx - 1)
            if len(recent) >= 3:
                add("N3", " ".join(recent[-3:]), idx - 2)
            for style, marker in singles.get(token, []):
                add("S|" + style, marker, -1)
            for style, marker, pattern in phrases_by_last.get(token, []):
                size = len(pattern)
                if len(recent) >= size and recent[-size:] == pattern:
                    start = idx - size + 1
                    state = (style, marker)
                    if start >= next_start.get(state, 0):
                        add("S|" + style, marker, -1)
                        next_start[state] = start + size

        for (kind, value), (count, first_idx) in records.items():
            print(f"{kind}|{value}\t{count}\t{first_idx}")

    print(f"META|token_count\t{token_index}\t-1")

if __name__ == "__main__":
    main()
