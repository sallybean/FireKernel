#!/bin/zsh
# One-shot launchd runner (runs the job outside a TCC-restricted shell so it can reach the LAN).
# Usage: launch_job.sh <label> <command...>
#   Writes the job's stdout/stderr/rc to logs/<label>.{out,err,rc} via run_job.sh / run_repo_job.sh,
#   waits up to 300s for the rc marker, then boots the job out.
label="$1"; shift
dir="${FIRE_TV_ROOT:-${0:A:h}}"
uid=$(id -u)
svc="com.firetv.run.$label"
mkdir -p "$dir/launchd" "$dir/logs"
rm -f "$dir/logs/$label.rc" "$dir/logs/$label.out" "$dir/logs/$label.err"
launchctl bootout "gui/$uid/$svc" 2>/dev/null

# Build argv XML for the plist
args_xml=""
for a in "$@"; do
  esc=${a//&/&amp;}; esc=${esc//</&lt;}; esc=${esc//>/&gt;}
  args_xml+="        <string>$esc</string>"$'\n'
done
plist="$dir/launchd/$svc.plist"
cat > "$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$svc</string>
    <key>ProgramArguments</key>
    <array>
$args_xml    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
    <key>ProcessType</key>
    <string>Background</string>
</dict>
</plist>
EOF

launchctl bootstrap "gui/$uid" "$plist" || { echo "bootstrap failed"; exit 1; }

elapsed=0
while [ ! -f "$dir/logs/$label.rc" ] && [ $elapsed -lt 1800 ]; do
  sleep 0.5
  elapsed=$((elapsed + 1))
done
if [ ! -f "$dir/logs/$label.rc" ]; then
  echo "TIMEOUT waiting for $label"
  launchctl bootout "gui/$uid/$svc" 2>/dev/null
  exit 124
fi
sleep 0.3
launchctl bootout "gui/$uid/$svc" 2>/dev/null
echo "rc=$(cat "$dir/logs/$label.rc")"
