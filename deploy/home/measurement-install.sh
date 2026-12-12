#!/usr/bin/env bash
# Install only the private collector and its units.
set -euo pipefail
umask 077

base=/opt/vidfetch-home
kit=$base/kit
state=/var/lib/vidfetch-home
directory=$state/measurement
unitdir=/etc/systemd/system
service=vidfetch-home-measurement.service
timer=vidfetch-home-measurement.timer

if [[ ${1:-} == --dry-run ]]; then
  printf '%s\n' 'Vérifier la release signée et ouvrir sept jours de collecte agrégée privée.'
  exit 0
fi
[[ $EUID == 0 ]]
exec 9>"$state/change.lock"
flock -w 120 9

rollback() {
  if [[ -f $unitdir/$timer ]]; then systemctl disable --now "$timer"; fi
  if [[ -f $unitdir/$service ]]; then systemctl stop "$service"; fi
  rm -f -- "$unitdir/$service" "$unitdir/$timer" "$kit/weekly_measurement.py"
  systemctl daemon-reload
}
if [[ ${1:-} == --rollback ]]; then
  [[ -f $directory/managed ]]
  rollback
  exit 0
fi

stage=${2:-}
release=${3:-}
[[ ${1:-} == --apply && $stage == /root/vidfetch-measurement.* && -d $stage && ! -L $stage ]]
[[ $(stat -c '%u:%a' "$stage") == 0:700 && $release =~ ^[a-f0-9]{40}$ ]]
[[ $(readlink -f "$base/current") == "$base/releases/$release" ]]
for name in weekly_measurement.py "$service" "$timer"; do
  [[ -f $stage/$name && ! -L $stage/$name && $(stat -c %u "$stage/$name") == 0 ]]
done
/usr/bin/python3 -B "$kit/pull.py" --eligible
systemctl is-active --quiet vidfetch-home-worker.service
/usr/bin/python3 -B - "$base/current" <<'PY'
from pathlib import Path
import sys
root = Path(sys.argv[1])
assert b"vidfetch_public_measurement_v1" in (root / "backend/vidfetch-public-worker.cjs").read_bytes()
assert b"measurePublicTransfer" in (root / "backend/vidfetch-gateway.cjs").read_bytes()
PY

/usr/bin/python3 -B "$kit/control.py" services --save "$stage/services-before.json"
if [[ ! -f $directory/managed ]]; then
  [[ ! -e $directory && ! -e $unitdir/$service && ! -e $unitdir/$timer && ! -e $kit/weekly_measurement.py ]]
  install -d -m 0700 "$directory"
  touch "$directory/managed"
fi
[[ $(stat -c '%u:%a' "$directory") == 0:700 ]]
trap 'status=$?; if (( status != 0 )); then rollback; fi' EXIT
install -T -m 0755 "$stage/weekly_measurement.py" "$kit/weekly_measurement.py"
install -T -m 0644 "$stage/$service" "$unitdir/$service"
install -T -m 0644 "$stage/$timer" "$unitdir/$timer"
systemd-analyze verify "$unitdir/$service" "$unitdir/$timer"
systemctl daemon-reload
/usr/bin/python3 -B "$kit/weekly_measurement.py" --arm
systemctl enable --now "$timer"
systemctl start "$service"
systemctl is-active --quiet "$timer"
/usr/bin/python3 -B "$kit/control.py" services --compare "$stage/services-before.json"
