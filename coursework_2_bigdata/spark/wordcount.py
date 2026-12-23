#!/usr/bin/env python3
"""Spark Word Count. Timing covers Spark job execution after session creation."""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

from pyspark.sql import SparkSession

TOKEN_RE = re.compile(r"[\w]+", flags=re.UNICODE)


def tokenize(line: str):
    return [token.casefold() for token in TOKEN_RE.findall(line)]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", help="Input path visible to the Spark driver/workers")
    args = parser.parse_args()

    spark = (
        SparkSession.builder
        .appName("CourseworkWordCount")
        .master("spark://spark-master:7077")
        .config("spark.executor.cores", "2")
        .config("spark.cores.max", "2")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    started = time.perf_counter()
    counts = (
        spark.sparkContext.textFile(args.input)
        .flatMap(tokenize)
        .map(lambda word: (word, 1))
        .reduceByKey(lambda left, right: left + right)
        .cache()
    )
    token_count = counts.values().sum()
    unique_words = counts.count()
    elapsed = time.perf_counter() - started

    print(json.dumps({
        "platform": "spark",
        "elapsed_seconds": elapsed,
        "input_bytes": Path(args.input).stat().st_size,
        "token_count": int(token_count),
        "unique_words": int(unique_words),
        "note": "Excludes Spark session/cluster startup; includes distributed job execution."
    }, indent=2, ensure_ascii=False))
    spark.stop()


if __name__ == "__main__":
    main()
