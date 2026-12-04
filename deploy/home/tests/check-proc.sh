#!/usr/bin/env bash
set -euo pipefail

kit=$(cd -- "$(dirname -- "$0")/.." && pwd)
node=$(command -v node)
for role in worker relay; do
  unit=$kit/systemd/vidfetch-home-$role.service
  mapfile -t settings < <(awk '/^(RestrictNamespaces|SystemCallArchitectures|ProtectHostname|ProtectClock|ProtectProc|ProcSubset)=/' "$unit")
  [[ ${#settings[@]} == 6 ]]
  properties=()
  for setting in "${settings[@]}"; do properties+=("--property=$setting"); done
  systemd-run --quiet --wait --collect --pipe \
    --property=DynamicUser=yes --property=PrivateNetwork=yes --property=NoNewPrivileges=yes \
    --property=CapabilityBoundingSet= "${properties[@]}" "$node" --input-type=commonjs -e '
      const assert = require("node:assert/strict");
      const { existsSync, readFileSync, statSync } = require("node:fs");
      assert(process.getuid() > 0);
      assert(statSync("/proc/self/ns/net").ino > 0);
      const status = readFileSync("/proc/self/status", "utf8");
      assert.match(status, /^CapEff:\s+0+$/m);
      assert.match(status, /^NoNewPrivs:\s+1$/m);
      assert(!existsSync("/proc/1/status"));
      assert(!existsSync("/proc/stat"));
      console.log("/proc/self/ns/net and /proc/self/status accessible under the unit restrictions");
    '
done
