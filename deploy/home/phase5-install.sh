#!/usr/bin/env bash
set -euo pipefail
umask 077

base=/opt/vidfetch-home
state=/var/lib/vidfetch-home
saved=$state/rollback/phase5
kit=$base/kit
timer=vidfetch-home-pull.timer
service=vidfetch-home-pull.service
recover=vidfetch-home-pull-recover.service
worker=vidfetch-home-worker.service
gateway=vidfetch-home-gateway.service
web=vidfetch-home-web.service
units=/etc/systemd/system
gh_version=2.102.0
gh_archive=gh_${gh_version}_linux_amd64.tar.gz
gh_sha=bb766f710eef8ede859c18578c72c327597cd4c8a85b06001b1f3843c6019386

if [[ ${1:-} == --dry-run ]]; then
  printf '%s\n' 'Sauvegarder et installer le vérificateur de provenance et les unités du pull VidFetch.'
  exit 0
fi
[[ $(id -u) == 0 && -f $state/rollback/phase4/complete ]]

rollback() {
  if [[ ! -d $saved ]]; then return; fi
  [[ ! -d $state/rollback/phase6 && ! -d $state/rollback/phase7 ]]
  local name previous current
  for name in "$timer" "$recover"; do
    if [[ -f $units/$name ]]; then systemctl disable --now "$name"; fi
  done
  if [[ -f $units/$service ]]; then systemctl stop "$service"; fi
  previous=$(readlink -- "$saved/current")
  current=$(readlink -- "$base/current")
  [[ $previous =~ ^/opt/vidfetch-home/releases/[a-f0-9]{40}$ && -d $previous ]]
  if [[ $current != "$previous" ]]; then
    ln -sfn -- "$previous" "$base/.phase5-rollback"
    mv -Tf -- "$base/.phase5-rollback" "$base/current"
    if /usr/bin/python3 -B "$kit/pull.py" --eligible; then
      systemctl restart "$worker" "$gateway" "$web"
    else
      systemctl stop "$worker"
      systemctl restart "$gateway" "$web"
    fi
  fi
  rm -f -- "$units/$timer" "$units/$service" "$units/$recover" "$kit/pull.py" "$kit/phase5-install.sh" "$base/tools/gh"
  cp -p -- "$saved/release.py" "$kit/release.py"
  systemctl daemon-reload
  if [[ -d $state/pull ]]; then mv -T -- "$state/pull" "$saved/pull"; fi
  mv -T -- "$saved" "${saved}-retour-$(date +%s%N)"
}

rollback_on_failure() {
  local status=$?
  if (( status != 0 )); then rollback; fi
}

if [[ ${1:-} == --rollback ]]; then
  rollback
  exit 0
fi

[[ ${1:-} == --apply && -d ${2:-} ]]
stage=$2
[[ $stage == /root/* && ! -L $stage && $(stat -c '%u:%a' "$stage") == 0:700 ]]
if [[ -f $saved/complete ]]; then
  systemctl is-enabled --quiet "$timer" "$recover"
  systemctl is-active --quiet "$timer"
  printf '%s\n' 'Phase 5 déjà installée.'
  exit 0
fi
for path in "$kit/pull.py" "$kit/phase5-install.sh" "$base/tools/gh" "$units/$timer" "$units/$service" "$units/$recover"; do
  [[ ! -e $path && ! -L $path ]]
done
for name in release.py pull.py phase5-install.sh "$timer" "$service" "$recover"; do
  [[ -f $stage/$name && ! -L $stage/$name && $(stat -c '%u' "$stage/$name") == 0 ]]
done
curl -q --silent --show-error --fail --noproxy '*' --proto '=https' --proto-redir '=https' \
  --location --max-redirs 3 --connect-timeout 8 --max-time 70 --max-filesize 67108864 \
  --output "$stage/$gh_archive" "https://github.com/cli/cli/releases/download/v${gh_version}/${gh_archive}"
printf '%s  %s\n' "$gh_sha" "$stage/$gh_archive" | sha256sum --check --status
tar -xOzf "$stage/$gh_archive" "${gh_archive%.tar.gz}/bin/gh" > "$stage/gh"
chmod 0755 "$stage/gh"
"$stage/gh" attestation verify --help > /dev/null

/usr/bin/python3 -B "$kit/control.py" services --save "$stage/services-before.json"
mkdir -- "$saved"
cp -P -- "$base/current" "$saved/current"
cp -p -- "$kit/release.py" "$saved/release.py"
trap rollback_on_failure EXIT
install -T -m 0755 "$stage/gh" "$base/tools/gh"
for name in release.py pull.py phase5-install.sh; do
  install -T -m 0755 "$stage/$name" "$kit/$name"
done
for name in "$timer" "$service" "$recover"; do
  install -T -m 0644 "$stage/$name" "$units/$name"
done
systemd-analyze verify "$units/$timer" "$units/$service" "$units/$recover"
systemctl daemon-reload
/usr/bin/python3 -B "$kit/pull.py" --eligible
systemctl enable "$recover"
systemctl enable --now "$timer"
/usr/bin/python3 -B "$kit/control.py" services --compare "$stage/services-before.json"
touch "$saved/complete"
printf '%s\n' 'Phase 5 installée. Minuteur VidFetch actif.'
