#!/bin/zsh
# Run a script from the fire-tv-cleanup tools inside launchd (gives LAN access on macOS).
# Usage: run_repo_job.sh <label> <script> [args...]
label="$1"; shift
script="$1"; shift
dir="${FIRE_TV_ROOT:-${0:A:h}}"
mkdir -p "$dir/logs"
cd "$dir/fire-tv-cleanup"
export TV_HOST="${TV_HOST:-${FIRE_TV_IP:-192.168.1.50}}"
"$dir/fire-tv-cleanup/tools/venv/bin/python" -I "$script" "$@" > "$dir/logs/$label.out" 2> "$dir/logs/$label.err"
rc=$?
echo "$rc" > "$dir/logs/$label.rc"
(sleep 1; launchctl remove "com.firetv.$label" >/dev/null 2>&1) &
exit $rc
