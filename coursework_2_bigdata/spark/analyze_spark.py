#!/usr/bin/env python3
"""Full PySpark analysis using the shared boundary-aware token sharding."""
from __future__ import print_function
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common.shard_text import write_shards

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", re.UNICODE)


def merge_pair(left, right):
    count = left[0] + right[0]
    indexes = [value for value in (left[1], right[1]) if value >= 0]
    return (count, min(indexes) if indexes else -1)


def parse_shard(item, lexicons):
    unused_path, content = item
    lines = content.splitlines()
    if not lines:
        return []
    metadata = json.loads(lines[0])
    text = "\n".join(lines[1:])
    tokens = [match.group(0).casefold().replace("’", "'")
              for match in TOKEN_RE.finditer(text)]
    owned = int(metadata["owned_tokens"])
    start = int(metadata["global_start"])
    global_char_start = int(metadata["global_char_start"])
    if owned > len(tokens):
        raise ValueError("Shard metadata exceeds the number of tokens")

    output = []
    for index in range(owned):
        token = tokens[index]
        absolute = start + index
        output.append(("W|" + token, (1, absolute)))
        if index + 2 <= len(tokens):
            output.append(("N2|" + " ".join(tokens[index:index + 2]), (1, absolute)))
        if index + 3 <= len(tokens):
            output.append(("N3|" + " ".join(tokens[index:index + 3]), (1, absolute)))

    joined = " ".join(tokens)
    owned_char_end = len(" ".join(tokens[:owned]))
    if owned > 0 and owned < len(tokens):
        owned_char_end += 1
    elif owned == len(tokens):
        owned_char_end = len(joined)

    for style, groups in lexicons["styles"].items():
        singles = set(term.casefold().replace("’", "'")
                      for term in groups.get("terms", []) if " " not in term)
        for index in range(owned):
            token = tokens[index]
            if token in singles:
                output.append(("S|" + style + "|" + token, (1, -1)))

        phrases = set(term.casefold().replace("’", "'")
                      for term in groups.get("terms", []) if " " in term)
        phrases.update(phrase.casefold().replace("’", "'")
                       for phrase in groups.get("phrases", []))
        for marker in phrases:
            position = 0
            count = 0
            while True:
                found = joined.find(marker, position)
                if found < 0 or found >= owned_char_end:
                    break
                count += 1
                absolute_char = global_char_start + found
                output.append(("P|{}|{}|{:020d}".format(style, marker, absolute_char), (1, -1)))
                position = found + len(marker)

    output.append(("META|token_count", (owned, -1)))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("--lexicons", default="/workspace/common/style_lexicons.json")
    parser.add_argument("--output", required=True)
    parser.add_argument("--top-k", type=int, default=30)
    parser.add_argument("--shard-tokens", type=int, default=500000)
    parser.add_argument("--min-partitions", type=int, default=4)
    parser.add_argument("--master", default="spark://spark-master:7077")
    args = parser.parse_args()
    if args.top_k < 1:
        raise SystemExit("--top-k must be >= 1")

    from pyspark import SparkConf, SparkContext
    from pyspark import StorageLevel

    input_bytes = os.path.getsize(args.input)
    shard_dir = os.path.join("/workspace/results", "spark_shards_" + Path(args.input).stem)
    prep_start = time.perf_counter()
    shard_info = write_shards(args.input, shard_dir, args.lexicons, args.shard_tokens)
    prep_seconds = time.perf_counter() - prep_start
    with open(args.lexicons, "r", encoding="utf-8") as stream:
        lexicons = json.load(stream)

    conf = (SparkConf().setAppName("CourseworkTextAnalysis")
            .setMaster(args.master)
            .set("spark.driver.host", os.environ.get("SPARK_DRIVER_HOST", "spark-worker"))
            .set("spark.driver.bindAddress", "0.0.0.0")
            .set("spark.executor.cores", "2")
            .set("spark.default.parallelism", str(max(args.min_partitions, 4))))
    started = time.perf_counter()
    sc = SparkContext(conf=conf)
    sc.setLogLevel("WARN")
    try:
        shard_uri = "file://" + os.path.abspath(shard_dir)
        reduced = (sc.wholeTextFiles(shard_uri, minPartitions=args.min_partitions)
                   .flatMap(lambda item: parse_shard(item, lexicons))
                   .reduceByKey(merge_pair)
                   .persist(StorageLevel.MEMORY_AND_DISK))

        token_count = (reduced.filter(lambda item: item[0] == "META|token_count")
                       .values().map(lambda pair: pair[0]).sum())
        unique_words = reduced.filter(lambda item: item[0].startswith("W|")).count()

        def top_for(prefix):
            values = reduced.filter(lambda item: item[0].startswith(prefix)).takeOrdered(
                args.top_k,
                key=lambda item: (-item[1][0], item[1][1], item[0])
            )
            return [[item[0][len(prefix):], item[1][0]] for item in values]

        words = top_for("W|")
        bigrams = top_for("N2|")
        trigrams = top_for("N3|")
        style_records = reduced.filter(lambda item: item[0].startswith("S|") or item[0].startswith("P|")).collect()
        reduced.unpersist()
    finally:
        sc.stop()
    elapsed = time.perf_counter() - started

    style_counts = {style: {} for style in lexicons["styles"]}
    phrase_positions = {}
    for key, pair in style_records:
        if key.startswith("S|"):
            unused, style, marker = key.split("|", 2)
            style_counts[style][marker] = pair[0]
        else:
            unused, style, marker, offset_text = key.split("|", 3)
            phrase_positions.setdefault((style, marker), []).append(int(offset_text))
    for (style, marker), positions in phrase_positions.items():
        last_end = 0
        count = 0
        for offset in sorted(positions):
            if offset >= last_end:
                count += 1
                last_end = offset + len(marker)
        style_counts[style][marker] = count

    scores, evidence = {}, {}
    for style, matches in style_counts.items():
        scores[style] = round(sum(matches.values()) * 1000 / max(token_count, 1), 4)
        evidence[style] = dict(sorted(matches.items(), key=lambda item: (-item[1], item[0])))
    ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    decision = lexicons.get("decision", {})
    minimum = decision.get("minimum_matches_per_1000_tokens", 0.5)
    margin = decision.get("minimum_lead_per_1000_tokens", 0.25)
    label = "undetermined"
    if ranked and ranked[0][1] >= minimum:
        second = ranked[1][1] if len(ranked) > 1 else 0
        if ranked[0][1] - second >= margin:
            label = ranked[0][0]

    result = {
        "token_count": int(token_count),
        "unique_words": int(unique_words),
        "word_frequencies": words,
        "ngrams": {"1": words, "2": bigrams, "3": trigrams},
        "style": {
            "label": label,
            "scores_per_1000_tokens": scores,
            "matched_markers": evidence
        },
        "input_bytes": input_bytes,
        "benchmark": {
            "platform": "apache_spark_parallel",
            "elapsed_seconds": round(elapsed, 6),
            "preprocessing_seconds": round(prep_seconds, 6),
            "end_to_end_seconds": round(elapsed + prep_seconds, 6),
            "map_shards": shard_info["shard_count"],
            "shard_tokens": args.shard_tokens,
            "min_partitions": args.min_partitions,
            "input_file": Path(args.input).name,
            "input_bytes": input_bytes,
            "timing_scope": "SparkContext startup, distributed shard reading, aggregation and result collection; excludes sharding and cluster startup."
        }
    }
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
