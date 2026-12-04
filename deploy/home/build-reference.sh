#!/usr/bin/env bash
set -euo pipefail

root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
reference=$root/deploy/home/production-reference.json
commit=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["commit"])' "$reference")
if [[ ${1:-} == --dry-run ]]; then
  printf 'Construction des trois bundles de référence depuis %s\n' "$commit"
  exit
fi
if [[ $# != 1 ]]; then
  printf 'Usage: %s <nouveau-répertoire-de-sortie>\n' "$0" >&2
  exit 64
fi
mkdir -- "$1"
output=$(cd -- "$1" && pwd)
temporary=$(mktemp -d)
cleanup() {
  git -C "$root" worktree remove --force -- "$temporary/source"
  rmdir -- "$temporary"
}
git -C "$root" worktree add --detach "$temporary/source" "$commit"
trap cleanup EXIT
cd -- "$temporary/source"
npm ci --ignore-scripts --no-audit --fund=false
node backend/ovh/build.mjs "$output/vidfetch-ovh.cjs"
node backend/public-worker/build.mjs "$output/vidfetch-public-worker.cjs"
node backend/gateway/build.mjs "$output/vidfetch-gateway.cjs"
for bundle in "$output"/*.cjs; do
  node --check "$bundle"
done
python3 - "$reference" "$output" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

reference = json.loads(Path(sys.argv[1]).read_text())
for name, expected in reference["bundles"].items():
    with (Path(sys.argv[2]) / name).open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise SystemExit(f"Empreinte inattendue : {name}")
    print(f"{actual}  {name}")
PY
