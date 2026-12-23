#!/usr/bin/env bash
# Exercise a checksum-verified DEB installation or AppImage in isolated X11.
set -euo pipefail

scripts=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)

verify_appimage_mount() {
  local launcher=$1 stage=$2 deadline=$((SECONDS + 35))
  local pid executable mount mount_type
  while kill -0 "$launcher" 2>/dev/null && (( SECONDS < deadline )); do
    while IFS= read -r pid; do
      executable=$(readlink "/proc/$pid/exe" 2>/dev/null) || continue
      [[ $executable == /tmp/.mount_*/*/lixity-desktop ]] || continue
      [[ -r /proc/$pid/environ ]] || continue
      if ! tr '\0' '\n' < "/proc/$pid/environ" | grep -Fx "APPIMAGE=$LIXITY_QA_EXECUTABLE" > /dev/null; then
        continue
      fi
      if ! tr '\0' '\n' < "/proc/$pid/environ" | grep -Fx "HOME=$HOME" > /dev/null; then
        continue
      fi
      read -r mount mount_type < <(findmnt -rn -o TARGET,FSTYPE -T "$executable") || continue
      [[ $mount == /tmp/.mount_* && $mount_type == fuse* ]] || continue
      printf 'Desktop executable: %s\nMount target: %s\nMount type: %s\n' \
        "$executable" "$mount" "$mount_type" > "$LIXITY_QA_OUTPUT/$stage-mount.txt"
      return 0
    done < <(pgrep -u "$UID" -x lixity-desktop || true)
    sleep 1
  done
  echo 'The selected AppImage did not start its synthetic desktop process from a FUSE mount.' >&2
  return 1
}

bundled_python() {
  local runtime=/usr/lib/Lixity/runtime
  if [[ $LIXITY_QA_EXECUTABLE == *.AppImage ]]; then
    # Read the candidate's bundled runtime. The app itself still starts through FUSE.
    (
      cd -- "$HOME"
      "$LIXITY_QA_EXECUTABLE" --appimage-extract 'usr/lib/Lixity/runtime/*'
    ) > "$LIXITY_QA_OUTPUT/$stage-seed.log" 2>&1 || return
    runtime="$HOME/squashfs-root/usr/lib/Lixity/runtime"
  fi
  printf '%s\n' "$runtime/python/bin/python3.12"
}

if [[ ${1:-} == --probe ]]; then
  stage=$2
  sample="$scripts/../../samples/first-look.md"
  export LANG=C.UTF-8 LC_ALL=C.UTF-8 XDG_SESSION_TYPE=x11 GTK_A11Y=1 NO_AT_BRIDGE=0
  export LIBGL_ALWAYS_SOFTWARE=1 WEBKIT_DISABLE_DMABUF_RENDERER=1 WEBKIT_DISABLE_COMPOSITING_MODE=1
  unset APPIMAGE_EXTRACT_AND_RUN APPIMAGE_EXTRACT_AND_RUN_FALLBACK
  if [[ $stage == writing ]]; then
    /usr/bin/python3 "$scripts/smoke_linux_webview.py" fixture
    export LIXITY_LANG=en
    command=("$LIXITY_QA_EXECUTABLE" "$HOME/native-writing/lixity.toml")
  elif [[ $stage == scene ]]; then
    engine=$(bundled_python)
    "$engine" -I -B "$scripts/smoke_linux_webview.py" scene-fixture \
      >> "$LIXITY_QA_OUTPUT/$stage-seed.log" 2>&1
    export LIXITY_LANG=en
    command=("$LIXITY_QA_EXECUTABLE" "$HOME/native-scene/lixity.toml")
  elif [[ $stage == dossier ]]; then
    LIXITY_QA_PYTHON=$(bundled_python)
    export LIXITY_QA_PYTHON LIXITY_LANG=en
    project="$HOME/native-dossier"
    "$LIXITY_QA_PYTHON" -I -B "$scripts/smoke_desktop_project_transition.py" seed "$project" \
      > "$LIXITY_QA_OUTPUT/dossier-seed.json" 2>> "$LIXITY_QA_OUTPUT/$stage-seed.log"
    "$LIXITY_QA_PYTHON" -I -B "$scripts/smoke_linux_webview.py" dossier-state "$project" \
      > "$LIXITY_QA_OUTPUT/dossier-before.json"
    sample="$project/harbour-manuscript.md"
    command=("$LIXITY_QA_EXECUTABLE" "$project/lixity.toml")
  elif [[ $stage == literary-review ]]; then
    engine=$(bundled_python)
    export LIXITY_LANG=en
    project="$HOME/native-literary-review"
    fixture="$scripts/smoke_desktop_literary_review.py"
    "$engine" -I -B "$fixture" seed "$project" > "$LIXITY_QA_OUTPUT/literary-seed.json"
    sample="$project/harbour-manuscript.md"
    command=("$LIXITY_QA_EXECUTABLE" "$project/lixity.toml")
  elif [[ $stage == transition ]]; then
    export LIXITY_LANG=en
    sample="$LIXITY_QA_PROJECT/harbour-manuscript.md"
    command=("$LIXITY_QA_EXECUTABLE" "$LIXITY_QA_PROJECT/lixity.toml")
  else
    command=("$LIXITY_QA_EXECUTABLE")
  fi
  openbox > "$LIXITY_QA_OUTPUT/$stage-window-manager.log" 2>&1 &
  window_manager=$!
  application=
  trap '
    if [[ -n $application ]]; then kill "$application" 2>/dev/null || true; fi
    kill "$window_manager" 2>/dev/null || true
    if [[ $stage == transition ]]; then
      # Finish closing this exact launcher before the next package can replace it.
      wait "$application" 2>/dev/null || true
    fi
  ' EXIT
  launch() {
    local phase=$1
    "${command[@]}" > "$LIXITY_QA_OUTPUT/$phase-app.log" 2>&1 &
    application=$!
    if [[ $LIXITY_QA_EXECUTABLE == *.AppImage ]]; then verify_appimage_mount "$application" "$phase"; fi
  }
  observe_literary_phase() {
    local phase=$1 deadline
    launch "$phase"
    timeout --kill-after=5s 240 /usr/bin/python3 "$scripts/smoke_linux_webview.py" "$phase" "$LIXITY_QA_OUTPUT" "$sample"
    deadline=$((SECONDS + 15))
    while kill -0 "$application" 2>/dev/null; do
      if (( SECONDS >= deadline )); then echo 'The synthetic literary-review window did not close.' >&2; return 1; fi
      sleep 0.1
    done
    wait "$application"
    application=
  }
  if [[ $stage == literary-review ]]; then
    observe_literary_phase literary-review
    "$engine" -I -B "$fixture" after-review "$project" > "$LIXITY_QA_OUTPUT/literary-after-review.json"
    "$engine" -I -B "$fixture" revise "$project" > "$LIXITY_QA_OUTPUT/literary-revise.json"
    observe_literary_phase literary-reopen
    "$engine" -I -B "$fixture" final "$project" > "$LIXITY_QA_OUTPUT/literary-final.json"
    exit
  fi
  launch "$stage"
  timeout --kill-after=5s 135 /usr/bin/python3 "$scripts/smoke_linux_webview.py" "$stage" "$LIXITY_QA_OUTPUT" "$sample"
  exit
fi

if [[ ${1:-} == --isolated ]]; then
  ip -o link show > "$LIXITY_QA_OUTPUT/network.txt"
  run_stage() {
    local stage=$1 profile budget=150
    if [[ $stage == literary-review ]]; then budget=550; fi
    profile=$(mktemp -d "$LIXITY_QA_TEMP/profile.XXXXXX") || return
    mkdir -m 700 "$profile/run" || return
    local result=0
    HOME="$profile" XDG_RUNTIME_DIR="$profile/run" XDG_CONFIG_HOME="$profile/config" \
      XDG_CACHE_HOME="$profile/cache" XDG_STATE_HOME="$profile/state" XDG_DATA_HOME="$profile/data" \
      timeout --kill-after=10s "$budget" xvfb-run -a -s '-screen 0 1440x950x24 -nolisten tcp' dbus-run-session -- \
      bash "$scripts/smoke_linux_webview.sh" --probe "$stage" \
      > "$LIXITY_QA_OUTPUT/$stage-session.log" 2>&1 || result=$?
    local sidecar="$profile/state/lixity/service/desktop-sidecar.log"
    if [[ -f $sidecar ]]; then cp -- "$sidecar" "$LIXITY_QA_OUTPUT/$stage-sidecar.log"; fi
    cat "$LIXITY_QA_OUTPUT/$stage-session.log"
    return "$result"
  }

  if [[ -n $LIXITY_QA_PROJECT ]]; then
    run_stage transition
    exit
  fi
  if [[ $LIXITY_QA_LITERARY == 1 ]]; then
    result=0
    run_stage literary-review || result=$?
    printf 'Lixity installed literary review exit: %s\n' "$result" > "$LIXITY_QA_OUTPUT/result.txt"
    exit "$result"
  fi
  if [[ $LIXITY_QA_DOSSIER == 1 ]]; then
    result=0
    run_stage dossier || result=$?
    printf 'Lixity installed dossier confirmation exit: %s\n' "$result" > "$LIXITY_QA_OUTPUT/result.txt"
    exit "$result"
  fi

  lixity=0
  run_stage lixity || lixity=$?
  printf 'Lixity offline example exit: %s\n' "$lixity" | tee "$LIXITY_QA_OUTPUT/result.txt"
  writing=0
  if [[ $2 == 1 ]]; then
    run_stage writing || writing=$?
    printf 'Lixity installed writing journey exit: %s\n' "$writing" | tee -a "$LIXITY_QA_OUTPUT/result.txt"
  fi
  scene=0
  if [[ $3 == 1 ]]; then
    run_stage scene || scene=$?
    printf 'Lixity installed scene witness exit: %s\n' "$scene" | tee -a "$LIXITY_QA_OUTPUT/result.txt"
  fi
  [[ $lixity == 0 && $writing == 0 && $scene == 0 ]]
  exit
fi

writing=0
scene=0
dossier=0
literary=0
project=
while [[ ${1:-} == --writing || ${1:-} == --scene-witness ]]; do
  if [[ $1 == --writing ]]; then
    writing=1
  else
    scene=1
  fi
  shift
done
if [[ ${1:-} == --dossier-confirmation ]]; then
  [[ $writing == 0 && $scene == 0 ]] || { echo 'Run the dossier confirmation probe separately.' >&2; exit 2; }
  dossier=1
  shift
fi
if [[ ${1:-} == --literary-review ]]; then
  [[ $writing == 0 && $scene == 0 && $dossier == 0 ]] || { echo 'Run the literary review probe separately.' >&2; exit 2; }
  literary=1
  shift
fi
if [[ ${1:-} == --retained-project ]]; then
  [[ $writing == 0 && $scene == 0 && $dossier == 0 && $literary == 0 && -n ${2:-} && -f $2/lixity.toml &&
    -f $2/harbour-manuscript.md && -f $2/desktop-transition-receipt.json ]] || {
    echo 'Expected a prepared synthetic project for the package transition.' >&2
    exit 2
  }
  project=$(realpath -- "$2")
  shift 2
fi

if [[ $# -ne 3 || ! -f $1 || ( $1 != *.deb && $1 != *.AppImage ) || ! $2 =~ ^[a-f0-9]{64}$ ]]; then
  echo "Usage: $0 [--writing] [--scene-witness] INSTALLER.deb|INSTALLER.AppImage EXPECTED_SHA256 NEW_EVIDENCE_DIRECTORY" >&2
  echo "       $0 --retained-project PROJECT INSTALLER.deb|INSTALLER.AppImage EXPECTED_SHA256 NEW_EVIDENCE_DIRECTORY" >&2
  echo "       $0 --dossier-confirmation INSTALLER.deb|INSTALLER.AppImage EXPECTED_SHA256 NEW_EVIDENCE_DIRECTORY" >&2
  echo "       $0 --literary-review INSTALLER.deb|INSTALLER.AppImage EXPECTED_SHA256 NEW_EVIDENCE_DIRECTORY" >&2
  exit 2
fi
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 || $EUID == 0 ]]; then
  echo 'Run this check as an ordinary user on a disposable Linux x86-64 system.' >&2
  exit 2
fi

package=$(realpath -- "$1")
printf '%s  %s\n' "$2" "$package" | sha256sum --strict -c -
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
dependencies=(libwebkit2gtk-4.1-0)
if [[ $package == *.deb ]]; then
  if [[ $(dpkg-deb -f "$package" Package) != lixity || $(dpkg-deb -f "$package" Architecture) != amd64 ]]; then
    echo 'Expected a Lixity amd64 DEB.' >&2
    exit 2
  fi
  version=$(dpkg-deb -f "$package" Version)
  if [[ $(dpkg-query -W -f='${Status} ${Version} ${Architecture}' lixity) != "install ok installed $version amd64" ]]; then
    echo 'Install the verified DEB on the test system before running this check.' >&2
    exit 2
  fi
  dpkg-deb --control "$package" "$temp/control"
  # Use the DEB's file inventory to catch stale or modified installed payloads.
  (cd / && md5sum --quiet --strict -c "$temp/control/md5sums")
  executable=/usr/bin/lixity-desktop
  dependencies=(lixity "${dependencies[@]}")
else
  [[ -c /dev/fuse ]] || { echo 'The AppImage check requires /dev/fuse.' >&2; exit 2; }
  executable=$package
  chmod u+x -- "$executable"
  dependencies+=(libfuse2)
fi
mkdir -- "$3"
output=$(realpath -- "$3")
{
  printf 'Installer: %s\nSHA-256: %s\nArchitecture: %s\n' "$(basename -- "$package")" "$2" "$(uname -m)"
  cat /etc/os-release
  dpkg-query -W "${dependencies[@]}"
  printf 'Display: Xvfb with software rendering\n'
} > "$output/environment.txt"

# Add only loopback to a private network namespace and run GUI probes as the caller.
sudo unshare --net -- bash -euc '
  ip link set lo up
  exec runuser -u "$1" -- env LIXITY_QA_OUTPUT="$2" LIXITY_QA_TEMP="$3" \
    LIXITY_QA_EXECUTABLE="$4" LIXITY_QA_PROJECT="$8" LIXITY_QA_DOSSIER="$9" LIXITY_QA_LITERARY="${10}" bash "$5" --isolated "$6" "$7"
' qa "$(id -un)" "$output" "$temp" "$executable" "$scripts/smoke_linux_webview.sh" "$writing" "$scene" "$project" "$dossier" "$literary"
