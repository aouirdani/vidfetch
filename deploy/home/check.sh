#!/usr/bin/env bash
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
shellcheck deploy/home/*.sh
python3 -m unittest discover -s deploy/home/tests -v
if [[ ${VIDFETCH_CHECK_NETLINK:-0} == 1 ]]; then
  python3 deploy/home/tests/render-policy.py | nft --check -f -
fi
node backend/tests/run.mjs
node backend/gateway/run-tests.mjs
node_modules/.bin/tsx --test --test-concurrency=1 tests/ovh-admission.test.ts tests/ovh-ready-dependencies.test.ts
