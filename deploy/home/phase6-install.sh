#!/usr/bin/env bash
set -euo pipefail
umask 077

base=/opt/vidfetch-home/kit
state=/var/lib/vidfetch-home
saved=$state/rollback/phase6-kit
files=(control.py recipe.py Caddyfile)

if [[ ${1:-} == --dry-run ]]; then
  printf '%s\n' 'Sauvegarder et installer le code de recette du kit VidFetch.'
  exit 0
fi
[[ $(id -u) == 0 && -f $state/rollback/phase5/complete ]]

restore() {
  local name
  for name in "${files[@]}"; do
    if [[ -f $saved/$name ]]; then
      cp -p -- "$saved/$name" "$base/$name"
    elif [[ -f $saved/$name.absent ]]; then
      rm -f -- "$base/$name"
    fi
  done
  mv -T -- "$saved" "${saved}-retour-$(date +%s%N)"
}

if [[ ${1:-} == --rollback ]]; then
  if [[ -d $saved ]]; then
    /usr/bin/python3 -B "$base/control.py" phase6 --rollback
    exec 9>>"$state/change.lock"
    flock -x 9
    restore
  fi
  exit 0
fi

stage=${2:-}
[[ ${1:-} == --apply && $stage == /root/* && -d $stage && ! -L $stage && $(stat -c '%u:%a' "$stage") == 0:700 ]]
exec 9>>"$state/change.lock"
flock -x 9
if [[ -f $saved/complete ]]; then
  for name in "${files[@]}"; do cmp -s -- "$stage/$name" "$base/$name"; done
  printf '%s\n' 'Kit local de recette déjà installé.'
  exit 0
fi
[[ ! -e $saved && ! -L $saved ]]
for name in "${files[@]}"; do [[ -f $stage/$name && ! -L $stage/$name && $(stat -c '%u' "$stage/$name") == 0 ]]; done
/opt/vidfetch-home/tools/caddy validate --config "$stage/Caddyfile" --adapter caddyfile > /dev/null 2>&1
mkdir -- "$saved"
for name in "${files[@]}"; do
  if [[ -f $base/$name ]]; then
    cp -p -- "$base/$name" "$saved/$name"
  else
    touch "$saved/$name.absent"
  fi
done

install_files() {
  local name
  for name in control.py recipe.py; do install -T -m 0755 "$stage/$name" "$base/$name" || return; done
  install -T -m 0644 "$stage/Caddyfile" "$base/Caddyfile"
}

if ! install_files; then
  restore
  exit 1
fi
touch "$saved/complete"
printf '%s\n' 'Kit local de recette installé.'
