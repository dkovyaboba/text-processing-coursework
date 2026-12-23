#!/usr/bin/env python3
"""Sequential reference implementation for the coursework text-analysis tasks."""
from __future__ import annotations
import argparse
import json
import time
from pathlib import Path
import sys

# Make the repository root importable when this file is executed as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.text_analysis import analyze_file

def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze a UTF-8 corpus file sequentially.")
    parser.add_argument("input", help="Path to a UTF-8 text file")
    parser.add_argument("--lexicons", default="common/style_lexicons.json")
    parser.add_argument("--top-k", type=int, default=30)
    parser.add_argument("--output", help="Optional path for full JSON analysis")
    args = parser.parse_args()
    started = time.perf_counter()
    result, input_bytes = analyze_file(args.input, args.lexicons, args.top_k)
    elapsed = time.perf_counter() - started
    result["benchmark"] = {
        "platform": "python_sequential",
        "elapsed_seconds": round(elapsed, 6),
        "input_file": Path(args.input).name,
        "input_bytes": input_bytes,
        "timing_scope": "file read, tokenization, frequency counts, n-grams and dictionary scoring"
    }
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)

if __name__ == "__main__":
    main()
