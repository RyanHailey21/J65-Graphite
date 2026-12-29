#!/usr/bin/env bash
# Prepare a cloud-safe Graphite checkout. No credentials here.
set -euo pipefail
if [[ $# != 1 || $1 != antigravity ]]; then
    echo "Usage: bash tools/setup_graphite_cloud.sh antigravity" >&2
    exit 2
fi
cd "$(dirname "${BASH_SOURCE[0]}")/.."
git --version
python3 --version
# Use the same offline recipe and strict controller checks as revision CI.
g++ --version
if ! python3 -c 'import yaml' 2>/dev/null; then
    python3 -m pip install --only-binary=:all: --target build/cloud-python PyYAML
    export PYTHONPATH="$PWD/build/cloud-python${PYTHONPATH:+:$PYTHONPATH}"
fi
python3 -c 'import yaml; print("PyYAML", yaml.__version__)'
python3 check.py -q
