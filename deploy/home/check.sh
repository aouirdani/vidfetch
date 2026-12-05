#!/usr/bin/env bash
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
shellcheck deploy/home/*.sh deploy/home/tests/*.sh
python3 -m unittest discover -s deploy/home/tests -v
if [[ ${VIDFETCH_CHECK_NETLINK:-0} == 1 ]]; then
  python3 deploy/home/tests/render-policy.py | nft --check -f -
fi
if [[ ${VIDFETCH_CHECK_PROC:-0} == 1 ]]; then
  bash deploy/home/tests/check-proc.sh
fi
node backend/tests/run.mjs
node backend/gateway/run-tests.mjs --home
node_modules/.bin/tsx --test --test-concurrency=1 tests/ovh-admission.test.ts tests/ovh-ready-dependencies.test.ts
