#!/usr/bin/env bash
# Check a package replacement on a disposable Linux system.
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
baseline_name=$(basename -- "$baseline")
replacement_name=$(basename -- "$replacement")
baseline_version=
replacement_version=
same_version=true
phases=(baseline replacement restored)
if [[ $baseline_name != "$replacement_name" ]]; then
  # Different-version checks use only the shared project format and run forward.
  version_component='(0|[1-9][0-9]*)'
  package_pattern="^Lixity_(${version_component}\.${version_component}\.${version_component})_amd64\.(deb|AppImage)$"
  if [[ ! $baseline_name =~ $package_pattern ]]; then
    echo 'Expected a versioned Lixity amd64 baseline package.' >&2
    exit 2
  fi
  baseline_version=${BASH_REMATCH[1]}
  baseline_kind=${BASH_REMATCH[5]}
  if [[ ! $replacement_name =~ $package_pattern || ${BASH_REMATCH[5]} != "$baseline_kind" ]]; then
    echo 'Expected a versioned Lixity amd64 replacement of the same package type.' >&2
    exit 2
  fi
  replacement_version=${BASH_REMATCH[1]}
  if ! printf '%s\n' "$baseline_version" "$replacement_version" | LC_ALL=C sort -V -C; then
    echo 'Expected a newer replacement version.' >&2
    exit 2
  fi
  same_version=false
  phases=(baseline replacement)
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
  baseline_deb_version=$(dpkg-deb -f "$baseline" Version)
  replacement_deb_version=$(dpkg-deb -f "$replacement" Version)
  if "$same_version"; then
    [[ $baseline_deb_version == "$replacement_deb_version" ]]
  elif [[ $baseline_deb_version != "$baseline_version" || $replacement_deb_version != "$replacement_version" ]]; then
    echo 'DEB versions must match the forward transition package filenames.' >&2
    exit 2
  fi
else
  echo 'Expected DEB files or AppImages.' >&2
  exit 2
fi

project_fixture() {
  local runtime=$1
  shift
  if ! "$same_version"; then
    set -- --shared-project "$@"
  fi
  "$runtime/python/bin/python3.12" -I -B "$scripts/smoke_desktop_project_transition.py" "$@" "$project"
}

check_runtime_version() {
  local expected=$1 receipt=$2
  if [[ -n $expected ]] && ! jq -e --arg expected "$expected" '.runtime.lixity_version == $expected' "$receipt" > /dev/null; then
    printf 'Expected Lixity runtime %s in %s.\n' "$expected" "$(basename -- "$receipt")" >&2
    exit 2
  fi
}

check_phase() {
  local phase=$1 package=$2 digest=$3 runtime=$4 expected_version=${5:-}
  if [[ $package == *.deb && $phase != baseline ]]; then
    sudo dpkg --install "$package" | tee "$output/$phase-install.log"
  fi
  bash "$scripts/smoke_linux_webview.sh" --retained-project "$project" "$package" "$digest" "$output/$phase"
  project_fixture "$runtime" verify | tee "$output/$phase-project.json"
  check_runtime_version "$expected_version" "$output/$phase-project.json"
}

# For DEB, install the exact baseline with its dependencies before calling this script.
project_fixture "$baseline_runtime" seed | tee "$output/seed-project.json"
check_runtime_version "$baseline_version" "$output/seed-project.json"
check_phase baseline "$baseline" "$2" "$baseline_runtime" "$baseline_version"
check_phase replacement "$replacement" "$4" "$replacement_runtime" "$replacement_version"
if "$same_version"; then
  check_phase restored "$baseline" "$2" "$baseline_runtime"
fi

seeded_state=$(jq -ceS 'select(.ok and .phase == "seed" and .changed).state' "$output/seed-project.json")
for phase in "${phases[@]}"; do
  state=$(jq -ceS 'select(.ok and .phase == "verify" and (.changed | not)).state' "$output/$phase-project.json")
  test "$state" = "$seeded_state"
done
if "$same_version"; then
  printf 'Same-version baseline, replacement and reversal preserved the synthetic project.\n'
else
  printf 'Forward replacement from %s to %s preserved the shared synthetic project.\n' \
    "$baseline_version" "$replacement_version"
fi | tee "$output/result.txt"
