#!/usr/bin/env python3
"""Hadoop Streaming mapper for pre-sharded, boundary-aware text analysis."""
import json
import re
import sys

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", re.UNICODE)


def main():
    first_line = sys.stdin.readline()
    if not first_line:
        return
    metadata = json.loads(first_line)
    text = sys.stdin.read()
    tokens = [match.group(0).casefold().replace("’", "'")
              for match in TOKEN_RE.finditer(text)]
    owned = int(metadata["owned_tokens"])
    global_start = int(metadata["global_start"])
    global_char_start = int(metadata["global_char_start"])
    if owned > len(tokens):
        raise ValueError("Shard metadata exceeds the number of tokens")

    with open("style_lexicons.json", "r", encoding="utf-8") as stream:
        lexicons = json.load(stream)

    records = {}

    def add(key, count, first_index):
        if key not in records:
            records[key] = [count, first_index]
        else:
            records[key][0] += count
            if first_index >= 0:
                old = records[key][1]
                records[key][1] = first_index if old < 0 else min(old, first_index)

    singles = {}
    phrases = set()
    for style, groups in lexicons["styles"].items():
        for term in groups.get("terms", []):
            marker = term.casefold().replace("’", "'")
            if " " in marker:
                phrases.add((style, marker))
            else:
                singles.setdefault(marker, set()).add(style)
        for phrase in groups.get("phrases", []):
            phrases.add((style, phrase.casefold().replace("’", "'")))

    for index in range(owned):
        token = tokens[index]
        absolute_index = global_start + index
        add("W|" + token, 1, absolute_index)
        if index + 2 <= len(tokens):
            add("N2|" + " ".join(tokens[index:index + 2]), 1, absolute_index)
        if index + 3 <= len(tokens):
            add("N3|" + " ".join(tokens[index:index + 3]), 1, absolute_index)
        for style in singles.get(token, set()):
            add("S|" + style + "|" + token, 1, -1)

    joined = " ".join(tokens)
    owned_char_end = len(" ".join(tokens[:owned]))
    if owned > 0 and owned < len(tokens):
        owned_char_end += 1
    elif owned == len(tokens):
        owned_char_end = len(joined)

    for style, marker in phrases:
        position = 0
        count = 0
        while True:
            found = joined.find(marker, position)
            if found < 0 or found >= owned_char_end:
                break
            count += 1
            absolute_char = global_char_start + found
            add("P|{}|{}|{:020d}".format(style, marker, absolute_char), 1, -1)
            position = found + len(marker)

    add("META|token_count", owned, -1)
    for key in sorted(records):
        count, first_index = records[key]
        print("{}\t{}\t{}".format(key, count, first_index))


if __name__ == "__main__":
    main()
