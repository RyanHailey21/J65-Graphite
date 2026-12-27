#!/usr/bin/env bash
# Run from the attachment. Creation prints only the new path.
set -euo pipefail
if [[ $# == 1 && $1 =~ ^[0-9a-f]{40}$ ]]; then
    action=create sha=$1
elif [[ $# == 3 && ( $1 == --inspect || $1 == --remove ) && $2 =~ ^[0-9a-f]{40}$ ]]; then
    action=$1 sha=$2 review=$3
else
    echo "Usage: worktree.sh SHA | worktree.sh (--inspect|--remove) SHA PATH" >&2
    exit 2
fi
fail() { echo "$*" >&2; exit 1; }
root=$(git rev-parse --show-toplevel)
cd -P "$root"
[[ -d .git && ! -L .git ]] || fail "Run from the main attachment, outside linked worktrees"
[[ ! -L build && ! -L build/neon-reviews ]] || fail "Refusing linked review directory"
base="$PWD/build/neon-reviews"
if [[ $action == create ]]; then
    git fetch --quiet --no-tags --no-write-fetch-head --no-recurse-submodules origin "$sha"
    [[ $(git rev-parse --verify "$sha^{commit}") == "$sha" ]] || fail "Unexpected commit"
    mkdir -p "$base"
    review=$(mktemp -d "$base/${sha:0:12}.XXXXXXXX")
    if ! git -c core.hooksPath=/dev/null worktree add --quiet --detach "$review" "$sha"; then
        rmdir -- "$review" 2>/dev/null || true  # Only an empty reservation is disposable.
        fail "Worktree setup failed at $review"
    fi
fi

[[ ${review%/*} == "$base" && ${review##*/} =~ ^${sha:0:12}\.[a-zA-Z0-9]{8}$ &&
   ! -L $review && -f $review/.git && ! -L $review/.git ]] || fail "Invalid review path"
common=$(git rev-parse --path-format=absolute --git-common-dir)
[[ $(git -C "$review" rev-parse --path-format=absolute --git-common-dir) == "$common" ]] ||
    fail "Review belongs to a different repository"
branch=$(git -C "$review" branch --show-current)
[[ -z $branch && $(git -C "$review" rev-parse HEAD) == "$sha" ]] || fail "Expected detached $sha"
changes=$(git -C "$review" status --porcelain=v1 --ignored --untracked-files=all --ignore-submodules=none)
if [[ -n $changes ]]; then
    printf '%s\n' "$changes"
    [[ $action == --inspect ]] || fail "Preserving files in $review"
fi
case "$action" in
    create) printf '%s\n' "$review" ;;
    --inspect)
        git -C "$review" diff --no-ext-diff --no-textconv --binary HEAD --
        printf 'Inspected %s at %s\n' "$review" "$sha"
        ;;
    --remove) git -c core.hooksPath=/dev/null worktree remove -- "$review" ;;
esac
