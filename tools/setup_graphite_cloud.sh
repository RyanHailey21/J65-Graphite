#!/usr/bin/env bash
# Prepare a reproducible, cloud-safe Graphite checkout. No credentials here.
set -euo pipefail
mode="${1:-codex}"
case "$mode" in codex|codex-native|antigravity) ;; *) echo "Use codex, codex-native or antigravity" >&2; exit 2 ;; esac
cd "$(dirname "${BASH_SOURCE[0]}")/.."
git --version
python3 --version
if [[ "$mode" == codex ]]; then
    export PATH="$HOME/.local/bin:$PATH"
    if ! command -v agy >/dev/null; then
        curl --fail --silent --show-error --location https://antigravity.google/cli/install.sh -o /tmp/graphite-agy-install.sh
        bash /tmp/graphite-agy-install.sh
        rm -f /tmp/graphite-agy-install.sh
    fi
    agy --version
    python3 - <<'PY'
import json
from pathlib import Path
p = Path.home() / '.gemini' / 'antigravity-cli' / 'settings.json'
p.parent.mkdir(parents=True, exist_ok=True)
data = json.loads(p.read_text()) if p.exists() else {}
data['modelProvider'] = 'gemini'
p.write_text(json.dumps(data, indent=2) + '\n')
PY
fi
if [[ "$mode" == antigravity && "${GRAPHITE_CODEX_NATIVE_CLI:-0}" == 1 ]]; then
    # Install only after the owner explicitly opts in via project environment.
    # This does not authenticate, migrate caches, or invoke a billed model.
    prefix="$HOME/.local/share/graphite-codex"
    if [[ ! -x "$prefix/node_modules/.bin/codex" ]]; then
        command -v npm >/dev/null || { echo "Native CLI setup needs Node/npm" >&2; exit 1; }
        npm install --prefix "$prefix" --no-audit --no-fund @openai/codex@0.175.0
    fi
    "$prefix/node_modules/.bin/codex" --version
fi
python3 check.py -q
