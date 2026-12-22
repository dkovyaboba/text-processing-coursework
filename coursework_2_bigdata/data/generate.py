#!/usr/bin/env python3
"""Generate deterministic UTF-8 text files for repeatable benchmarks."""
from __future__ import annotations

import argparse
from pathlib import Path

WORDS = (
    "текст данные обработка алгоритм система распределение кластер "
    "python hadoop spark mapreduce bigdata файл слово анализ"
).split()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--megabytes", type=int, nargs="+", default=[1, 10, 100])
    parser.add_argument("--output-dir", default="data/generated")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    sentence = (" ".join(WORDS) + "\n").encode("utf-8")

    for size_mb in args.megabytes:
        target = size_mb * 1024 * 1024
        path = output_dir / f"text_{size_mb}mb.txt"
        with path.open("wb") as stream:
            written = 0
            while written < target:
                chunk = sentence[: target - written]
                stream.write(chunk)
                written += len(chunk)
        print(f"{path}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
