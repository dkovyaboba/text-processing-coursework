#!/usr/bin/env python3
"""Sequential Word Count benchmark. Timing covers file reading and counting."""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path

TOKEN_RE = re.compile(r"[\w]+", flags=re.UNICODE)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="Path to UTF-8 input text")
    parser.add_argument("--output", help="Optional JSON file for the word frequencies")
    args = parser.parse_args()

    started = time.perf_counter()
    text = Path(args.input).read_text(encoding="utf-8")
    counts = Counter(token.casefold() for token in TOKEN_RE.findall(text))
    elapsed = time.perf_counter() - started

    result = {
        "platform": "python",
        "elapsed_seconds": elapsed,
        "input_bytes": Path(args.input).stat().st_size,
        "token_count": sum(counts.values()),
        "unique_words": len(counts),
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.output:
        Path(args.output).write_text(
            json.dumps(counts.most_common(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
