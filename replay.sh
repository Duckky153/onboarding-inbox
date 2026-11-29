#!/bin/sh
# Runs the saved AI answers through the current code again, with no model call, and scores each run.
#   ./replay.sh
# Writes runs/scored-fixed.json, runs/repeat-fixed.json, runs/rules-scored-fixed.json and runs/demo-fixed.json.
# The runs made before the review fixes (runs/scored.json, runs/repeat.json, runs/rules-scored.json, runs/demo.json)
# are never rewritten.
set -eu
cd "$(dirname "$0")"
run() { env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN python3 "$@"; }
run read_set.py scored --tag scored-fixed --replay scored >/dev/null
run read_set.py scored --tag repeat-fixed --replay repeat >/dev/null
run read_set.py scored --tag rules-scored-fixed --reader baseline >/dev/null
run read_set.py demo --tag fixed --replay scored >/dev/null
for r in scored scored-fixed rules-scored rules-scored-fixed repeat repeat-fixed demo demo-fixed; do
  run score.py "runs/$r.json"
done
