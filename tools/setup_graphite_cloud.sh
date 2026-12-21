#!/usr/bin/env bash
# Prepare a reproducible, cloud-safe Graphite checkout. No credentials here.
set -euo pipefail
mode="${1:-codex}"
case "$mode" in codex|antigravity) ;; *) echo "Use codex or antigravity" >&2; exit 2 ;; esac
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
python3 check.py -q
