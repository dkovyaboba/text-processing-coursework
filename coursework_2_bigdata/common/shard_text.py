#!/usr/bin/env python3
"""Create independent token shards with right context for parallel analyzers."""
import argparse
import json
import os
import re
import shutil

TOKEN_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", re.UNICODE)


def required_lookahead(lexicons):
    maximum = 2
    for groups in lexicons.get("styles", {}).values():
        for phrase in groups.get("phrases", []):
            maximum = max(maximum, len(phrase.split()))
        for term in groups.get("terms", []):
            if " " in term:
                maximum = max(maximum, len(term.split()))
    return max(2, maximum - 1)


def write_shards(input_path, output_dir, lexicon_path, shard_tokens=100000):
    if shard_tokens < 1:
        raise ValueError("shard_tokens must be >= 1")
    with open(lexicon_path, "r", encoding="utf-8") as stream:
        lexicons = json.load(stream)
    lookahead = required_lookahead(lexicons)
    if os.path.isdir(output_dir):
        shutil.rmtree(output_dir)
    os.makedirs(output_dir)

    buffer = []
    global_start = 0
    global_char_start = 0
    shard_number = 0

    def write_one(owned_count, tokens, start_index, char_start, number):
        name = "part-{0:06d}.txt".format(number)
        path = os.path.join(output_dir, name)
        metadata = {
            "owned_tokens": owned_count,
            "global_start": start_index,
            "global_char_start": char_start,
            "lookahead_tokens": len(tokens) - owned_count
        }
        with open(path, "w", encoding="utf-8", newline="\n") as target:
            target.write(json.dumps(metadata) + "\n")
            target.write(" ".join(tokens) + "\n")

    with open(input_path, "r", encoding="utf-8-sig") as source:
        for line in source:
            for match in TOKEN_RE.finditer(line):
                buffer.append(match.group(0).casefold().replace("’", "'"))
                if len(buffer) >= shard_tokens + lookahead:
                    owned = buffer[:shard_tokens]
                    context = buffer[shard_tokens:shard_tokens + lookahead]
                    write_one(len(owned), owned + context, global_start, global_char_start, shard_number)
                    buffer = buffer[shard_tokens:]
                    global_start += len(owned)
                    global_char_start += sum(len(token) for token in owned) + len(owned)
                    shard_number += 1

    if buffer:
        write_one(len(buffer), buffer, global_start, global_char_start, shard_number)
        global_start += len(buffer)
        global_char_start += sum(len(token) for token in buffer) + len(buffer)
        shard_number += 1

    return {
        "shard_count": shard_number,
        "token_count": global_start,
        "lookahead_tokens": lookahead
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("output_dir")
    parser.add_argument("--lexicons", default="common/style_lexicons.json")
    parser.add_argument("--shard-tokens", type=int, default=100000)
    args = parser.parse_args()
    print(json.dumps(write_shards(
        args.input, args.output_dir, args.lexicons, args.shard_tokens
    ), indent=2))


if __name__ == "__main__":
    main()
