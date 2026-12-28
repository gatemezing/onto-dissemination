#!/bin/sh
# The fictional example: map examples/fictional/input/, fetch what it cites, validate it.
# Writes examples/fictional/oss-va.ttl, examples/fictional/reference/ and examples/fictional/results.md.
# Same environment as scripts/run.sh (RMLMAPPER_JAR, JAVA); extra arguments go to tests/validate.py.
set -eu
cd "$(dirname "$0")/.."
D=examples/fictional
RUN_DIR=$D NOTE="Every value is fictional: invented organisations, vehicles, vehicle type, authorisation and documents." \
  sh scripts/run.sh --list "$D/input/VAApplicationsList-fictional.json" --details "$D/input/VAApplicationDetails-fictional.json"
python3 -I scripts/fetch_reference.py --run "$D"
python3 -I tests/validate.py --run "$D" --fictional "$@"
