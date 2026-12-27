#!/usr/bin/env bash
# Prepare a cloud-safe Graphite checkout. No credentials here.
set -euo pipefail
if [[ $# != 1 || ( $1 != codex-native && $1 != antigravity ) ]]; then
    echo "Usage: bash tools/setup_graphite_cloud.sh codex-native|antigravity" >&2
    exit 2
fi
mode=$1
cd "$(dirname "${BASH_SOURCE[0]}")/.."
git --version
python3 --version
if [[ "$mode" == antigravity && "${GRAPHITE_CODEX_NATIVE_CLI:-0}" == 1 ]]; then
    # Install only after the owner explicitly opts in via project environment.
    # This does not authenticate, migrate caches, or invoke a billed model.
    prefix="$HOME/.local/share/graphite-codex"
    command -v npm >/dev/null || { echo "Native CLI setup needs Node/npm" >&2; exit 1; }
    npm install --prefix "$prefix" --no-audit --no-fund @openai/codex@latest
    "$prefix/node_modules/.bin/codex" --version
fi
python3 check.py -q
