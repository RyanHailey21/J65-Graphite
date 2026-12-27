#!/usr/bin/env bash
# Run in the attached Remote Agents repository. Only the path goes to stdout.
set -euo pipefail
if [[ $# != 1 || ! $1 =~ ^[0-9a-f]{40}$ ]]; then
    echo "Expected one full GitHub commit SHA" >&2
    exit 2
fi
root=$(git rev-parse --show-toplevel)
cd "$root"
git fetch --quiet --no-tags --no-write-fetch-head --no-recurse-submodules origin "$1"
[[ $(git rev-parse --verify "$1^{commit}") == "$1" ]]
[[ ! -L build && ! -L build/neon-reviews ]]
mkdir -p build/neon-reviews
review=$(mktemp -d "$PWD/build/neon-reviews/${1:0:12}.XXXXXXXX")
git -c core.hooksPath=/dev/null worktree add --quiet --detach "$review" "$1"
cd "$review"
branch=$(git branch --show-current)
changes=$(git status --porcelain --untracked-files=all)
[[ $(git rev-parse HEAD) == "$1" && -z $branch && -z $changes ]]
printf '%s\n' "$review"
