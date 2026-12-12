#!/usr/bin/env bash
# Install the trusted SEO promotion code independently of application archives.
set -euo pipefail
umask 077

base=/opt/vidfetch-home
state=/var/lib/vidfetch-home
kit=$base/kit
backup=$state/rollback/seo-manifest-lot1
previous=$base/releases/4497d1f3407cde67d2e0d58db290c34390a5956d
files=(public_contract.py seo.py seo_manifest.py seo-4497d1f.json seo-parity.py pull.py)

if [[ ${1:-} == --dry-run ]]; then
  printf '%s\n' 'Vérifier la référence 4497d1f sur le public et Caddy, puis installer le kit SEO avec sauvegarde.'
  exit 0
fi
[[ $EUID == 0 ]]
exec 9>"$state/change.lock"
flock -w 120 9

restore() {
  local name
  [[ -d $backup && $(readlink -f "$base/current") == "$previous" ]]
  for name in "${files[@]}"; do
    if [[ -f $backup/$name ]]; then
      cp -p -- "$backup/$name" "$kit/.$name.restore"
      mv -Tf -- "$kit/.$name.restore" "$kit/$name"
    else
      rm -f -- "$kit/$name"
    fi
  done
  mv -T -- "$backup" "$backup-restored-$(date +%s%N)"
}
if [[ ${1:-} == --rollback ]]; then
  restore
  exit 0
fi

stage=${2:-}
[[ ${1:-} == --apply && $stage == /root/vidfetch-seo-kit.* && -d $stage && ! -L $stage ]]
[[ $(stat -c '%u:%a' "$stage") == 0:700 && $(readlink -f "$base/current") == "$previous" ]]
for name in "${files[@]}"; do
  [[ -f $stage/$name && ! -L $stage/$name && $(stat -c %u "$stage/$name") == 0 ]]
done
if [[ -f $backup/complete ]]; then
  for name in "${files[@]}"; do cmp -s -- "$stage/$name" "$kit/$name"; done
  printf '%s\n' 'Kit SEO déjà installé et identique.'
  exit 0
fi
[[ ! -e $backup ]]
(
  cd "$kit"
  sha256sum --strict --check --status <<'CHECKS'
e432c5d87c174ab57876b7e55cbf5cbc99ce637dbf28f6a6416a30cd0f951905  public_contract.py
a88e8a5d184b6c4f2be2d72281f16cfc5b792709a33aaed1837bc03322fed30a  seo.py
feec448a9f2cd49d78a26aaf12dcd7a509af9375f2383e52432546b58bda6580  seo-parity.py
7d815921e199b981daec2255ded45b9dae7740f2891476b0ff0544649484d2df  pull.py
CHECKS
)
for name in seo_manifest.py seo-4497d1f.json; do [[ ! -e $kit/$name && ! -L $kit/$name ]]; done
systemctl is-active --quiet vidfetch-home-pull.timer
/usr/bin/python3 -B "$kit/pull.py" --eligible
/usr/bin/python3 -B "$kit/control.py" services --save "$stage/services-before.json"
install -T -m 0644 "$kit/common.py" "$stage/common.py"
/usr/bin/python3 -B "$stage/seo_manifest.py" --current "$base/current" --local
/usr/bin/python3 -B "$stage/seo_manifest.py" --current "$base/current"
mkdir -- "$backup"
for name in "${files[@]}"; do
  if [[ -f $kit/$name ]]; then cp -p -- "$kit/$name" "$backup/$name"; fi
done
trap 'status=$?; if (( status != 0 )); then restore; fi' EXIT
for name in "${files[@]}"; do
  mode=0755
  if [[ $name == *.json ]]; then mode=0644; fi
  install -T -m "$mode" "$stage/$name" "$kit/.$name.new"
  mv -Tf -- "$kit/.$name.new" "$kit/$name"
done
/usr/bin/python3 -B "$kit/pull.py" --eligible
/usr/bin/python3 -B "$kit/control.py" services --compare "$stage/services-before.json"
touch "$backup/complete"
printf '%s\n' 'Kit SEO installé, sauvegarde créée et contrôles existants verts.'
