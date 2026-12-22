#!/usr/bin/env bash
# Check a same-version replacement on a disposable Linux system.
set -euo pipefail

if [[ $# != 5 || ! -f $1 || ! -f $3 || ! $2 =~ ^[a-f0-9]{64}$ || ! $4 =~ ^[a-f0-9]{64}$ || $2 == "$4" ]]; then
  echo "Usage: $0 BASELINE_PACKAGE BASELINE_SHA256 REPLACEMENT_PACKAGE REPLACEMENT_SHA256 NEW_EVIDENCE_DIRECTORY" >&2
  exit 2
fi
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 || $EUID == 0 ]]; then
  echo 'Run this check as an ordinary user on a disposable Linux x86-64 system.' >&2
  exit 2
fi

scripts=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
baseline=$(realpath -- "$1")
replacement=$(realpath -- "$3")
if [[ $(basename -- "$baseline") != "$(basename -- "$replacement")" ]]; then
  echo 'Expected two builds of the same version and package type.' >&2
  exit 2
fi
printf '%s  %s\n' "$2" "$baseline" "$4" "$replacement" | sha256sum --strict -c -
mkdir -- "$5"
output=$(realpath -- "$5")
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
project="$temp/project"
baseline_runtime=/usr/lib/Lixity/runtime
replacement_runtime=$baseline_runtime

extract_runtime() {
  local package=$1 destination=$2
  chmod u+x -- "$package"
  mkdir -- "$destination"
  (cd -- "$destination" && "$package" --appimage-extract 'usr/lib/Lixity/runtime/*')
}

if [[ $baseline == *.AppImage ]]; then
  [[ -c /dev/fuse ]] || { echo 'The AppImage transition requires /dev/fuse.' >&2; exit 2; }
  extract_runtime "$baseline" "$temp/baseline" > "$output/baseline-runtime.log" 2>&1
  extract_runtime "$replacement" "$temp/replacement" > "$output/replacement-runtime.log" 2>&1
  baseline_runtime="$temp/baseline/squashfs-root/usr/lib/Lixity/runtime"
  replacement_runtime="$temp/replacement/squashfs-root/usr/lib/Lixity/runtime"
elif [[ $baseline == *.deb ]]; then
  for package in "$baseline" "$replacement"; do
    [[ $(dpkg-deb -f "$package" Package) == lixity && $(dpkg-deb -f "$package" Architecture) == amd64 ]]
  done
  [[ $(dpkg-deb -f "$baseline" Version) == "$(dpkg-deb -f "$replacement" Version)" ]]
else
  echo 'Expected DEB files or AppImages.' >&2
  exit 2
fi

check_phase() {
  local phase=$1 package=$2 digest=$3 runtime=$4
  if [[ $package == *.deb && $phase != baseline ]]; then
    sudo dpkg --install "$package" | tee "$output/$phase-install.log"
  fi
  bash "$scripts/smoke_linux_webview.sh" --retained-project "$project" "$package" "$digest" "$output/$phase"
  "$runtime/python/bin/python3.12" -I -B "$scripts/smoke_desktop_project_transition.py" verify "$project" \
    | tee "$output/$phase-project.json"
}

# For DEB, install the exact baseline with its dependencies before calling this script.
"$baseline_runtime/python/bin/python3.12" -I -B "$scripts/smoke_desktop_project_transition.py" seed "$project" \
  | tee "$output/seed-project.json"
check_phase baseline "$baseline" "$2" "$baseline_runtime"
check_phase replacement "$replacement" "$4" "$replacement_runtime"
check_phase restored "$baseline" "$2" "$baseline_runtime"

seeded_state=$(jq -ceS 'select(.ok and .phase == "seed" and .changed).state' "$output/seed-project.json")
for phase in baseline replacement restored; do
  state=$(jq -ceS 'select(.ok and .phase == "verify" and (.changed | not)).state' "$output/$phase-project.json")
  test "$state" = "$seeded_state"
done
printf 'Same-version baseline, replacement and reversal preserved the synthetic project.\n' | tee "$output/result.txt"
