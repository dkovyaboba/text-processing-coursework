#!/usr/bin/env bash
set -euo pipefail

INPUT_HOST="${1:?Usage: run_analysis.sh <input-file> [output-json]}"
OUTPUT_JSON="${2:-/workspace/results/hadoop_$(basename "${INPUT_HOST%.*}").json}"
HDFS_INPUT="/coursework/full-analysis-input"
HDFS_OUTPUT="/coursework/full-analysis-output"
TOP_K="${TOP_K:-30}"
SHARD_TOKENS="${SHARD_TOKENS:-500000}"
SHARD_DIR="/tmp/hadoop-analysis-shards"

if [[ ! -f "${INPUT_HOST}" ]]; then
  echo "Input file does not exist: ${INPUT_HOST}" >&2
  exit 1
fi
mkdir -p "$(dirname "${OUTPUT_JSON}")"
STREAMING_JAR="$(find /opt -path "*/share/hadoop/tools/lib/hadoop-streaming*.jar" -name 'hadoop-streaming*.jar' -print -quit)"
if [[ -z "${STREAMING_JAR}" ]]; then
  echo "Hadoop Streaming JAR was not found." >&2
  exit 1
fi

INPUT_BYTES="$(stat -c '%s' "${INPUT_HOST}")"
PREP_START="$(date +%s%N)"
python3 /workspace/common/shard_text.py "${INPUT_HOST}" "${SHARD_DIR}" \
  --lexicons /workspace/common/style_lexicons.json --shard-tokens "${SHARD_TOKENS}" \
  >/tmp/hadoop-sharding.json
PREP_END="$(date +%s%N)"
SHARD_COUNT="$(find "${SHARD_DIR}" -type f -name 'part-*.txt' | wc -l | tr -d ' ')"
if [[ "${SHARD_COUNT}" -lt 1 ]]; then
  echo "Sharding produced no part-*.txt files. Check the input, tokenizer and shard preparation log: /tmp/hadoop-sharding.json" >&2
  cat /tmp/hadoop-sharding.json >&2 || true
  exit 1
fi

UPLOAD_START="$(date +%s%N)"
hdfs dfs -rm -r -f "${HDFS_INPUT}" >/dev/null 2>&1 || true
hdfs dfs -mkdir -p "${HDFS_INPUT}"
hdfs dfs -put "${SHARD_DIR}"/part-*.txt "${HDFS_INPUT}/"
UPLOAD_END="$(date +%s%N)"
hdfs dfs -rm -r -f "${HDFS_OUTPUT}" >/dev/null 2>&1 || true

JOB_START="$(date +%s%N)"
if ! hadoop jar "${STREAMING_JAR}" \
  -D mapreduce.job.reduces=1 \
  -D mapreduce.input.fileinputformat.split.maxsize=134217728 \
  -D mapreduce.input.fileinputformat.split.minsize=1 \
  -files /workspace/hadoop/analyze_mapper.py,/workspace/hadoop/analyze_reducer.py,/workspace/common/style_lexicons.json \
  -cmdenv PYTHONIOENCODING=utf-8 \
  -mapper "python3 analyze_mapper.py" \
  -reducer "python3 analyze_reducer.py --top-k ${TOP_K}" \
  -input "${HDFS_INPUT}" \
  -output "${HDFS_OUTPUT}" >/tmp/hadoop-full-analysis.log 2>&1; then
  cat /tmp/hadoop-full-analysis.log >&2
  exit 1
fi
JOB_END="$(date +%s%N)"

hdfs dfs -cat "${HDFS_OUTPUT}/part-*" > /tmp/hadoop-analysis-result.json
python3 - "${INPUT_HOST}" "${OUTPUT_JSON}" "${INPUT_BYTES}" "${PREP_START}" "${PREP_END}" "${UPLOAD_START}" "${UPLOAD_END}" "${JOB_START}" "${JOB_END}" "${SHARD_COUNT}" "${SHARD_TOKENS}" <<'PY'
import json, pathlib, sys
input_path, output_path = sys.argv[1:3]
(input_bytes, prep_start, prep_end, upload_start, upload_end,
 job_start, job_end, shard_count, shard_tokens) = map(int, sys.argv[3:])
with open("/tmp/hadoop-analysis-result.json", encoding="utf-8") as stream:
    result = json.load(stream)
prep_seconds = (prep_end - prep_start) / 1e9
upload_seconds = (upload_end - upload_start) / 1e9
job_seconds = (job_end - job_start) / 1e9
result["input_bytes"] = input_bytes
result["benchmark"] = {
    "platform": "hadoop_mapreduce_parallel",
    "elapsed_seconds": round(job_seconds, 6),
    "preprocessing_seconds": round(prep_seconds, 6),
    "upload_seconds": round(upload_seconds, 6),
    "end_to_end_seconds": round(prep_seconds + upload_seconds + job_seconds, 6),
    "map_shards": shard_count,
    "shard_tokens": shard_tokens,
    "reducers": 1,
    "input_file": pathlib.Path(input_path).name,
    "input_bytes": input_bytes,
    "timing_scope": "Hadoop job submission through completion; includes mapper/reducer startup and shuffle, excludes sharding, HDFS upload and cluster startup."
}
pathlib.Path(output_path).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, indent=2))
PY
