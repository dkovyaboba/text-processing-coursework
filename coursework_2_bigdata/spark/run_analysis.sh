#!/usr/bin/env bash
set -euo pipefail

INPUT="\${1:?Usage: run_analysis.sh <input-file> [output-json]}"
OUTPUT="\${2:-/workspace/results/spark_$(basename "\${INPUT%.*}").json}"
TOP_K="\${TOP_K:-30}"
SHARD_TOKENS="\${SHARD_TOKENS:-100000}"
MIN_PARTITIONS="\${MIN_PARTITIONS:-4}"

if [[ ! -f "\${INPUT}" ]]; then
  echo "Input file does not exist: \${INPUT}" >&2
  exit 1
fi
mkdir -p "$(dirname "\${OUTPUT}")"

spark-submit \
  --master spark://spark-master:7077 \
  --conf spark.driver.host=benchmark \
  --conf spark.driver.bindAddress=0.0.0.0 \
  --conf spark.executor.cores=2 \
  --conf spark.executor.instances=1 \
  --conf spark.default.parallelism="\${MIN_PARTITIONS}" \
  /workspace/spark/analyze_spark.py "\${INPUT}" \
  --output "\${OUTPUT}" \
  --top-k "\${TOP_K}" \
  --shard-tokens "\${SHARD_TOKENS}" \
  --min-partitions "\${MIN_PARTITIONS}"
