#!/bin/zsh
label="$1"
dir="${FIRE_TV_ROOT:-${0:A:h}}"
PY="$dir/.venv/bin/python"
[ -x "$PY" ] || PY=python3
mkdir -p "$dir/logs"
cd "$dir"
"$PY" "$dir/jobs/$label.py" > "$dir/logs/$label.out" 2> "$dir/logs/$label.err"
rc=$?
echo "$rc" > "$dir/logs/$label.rc"
# Submitted launchd jobs default to KeepAlive, so remove the one-shot service before exiting.
(sleep 1; launchctl remove "com.firetv.$label" >/dev/null 2>&1) &
exit $rc
