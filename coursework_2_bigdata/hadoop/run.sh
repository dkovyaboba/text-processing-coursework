#!/usr/bin/env bash
set -euo pipefail

INPUT_HOST="${1:?Usage: run.sh <input-file> [hdfs-input-dir] [hdfs-output-dir]}"
HDFS_INPUT="${2:-/coursework/input}"
HDFS_OUTPUT="${3:-/coursework/output}"
STREAMING_JAR="$(find /opt -path "*/share/hadoop/tools/lib/hadoop-streaming*.jar" -name 'hadoop-streaming*.jar' -print -quit)"

if [[ -z "${STREAMING_JAR}" ]]; then
  echo "Hadoop Streaming JAR was not found." >&2
  exit 1
fi

hdfs dfs -mkdir -p "${HDFS_INPUT}"
hdfs dfs -put -f "${INPUT_HOST}" "${HDFS_INPUT}/input.txt"
hdfs dfs -rm -r -f "${HDFS_OUTPUT}" >/dev/null 2>&1 || true

START_NS="$(date +%s%N)"
hadoop jar "${STREAMING_JAR}" \
  -D mapreduce.job.reduces=1 \
  -files /workspace/hadoop/mapper.py,/workspace/hadoop/reducer.py \
  -mapper "python3 mapper.py" \
  -reducer "python3 reducer.py" \
  -input "${HDFS_INPUT}/input.txt" \
  -output "${HDFS_OUTPUT}" >/tmp/hadoop-wordcount.log 2>&1
END_NS="$(date +%s%N)"

python3 - "${START_NS}" "${END_NS}" "${INPUT_HOST}" <<'PY'
import json, pathlib, sys
start, end = map(int, sys.argv[1:3])
print(json.dumps({
    "platform": "hadoop_streaming",
    "elapsed_seconds": (end-start)/1e9,
    "input_bytes": pathlib.Path(sys.argv[3]).stat().st_size,
    "note": "Includes HDFS input upload and Hadoop job startup; excludes cluster startup."
}, indent=2))
PY

hdfs dfs -cat "${HDFS_OUTPUT}/part-*" | head -n 20
