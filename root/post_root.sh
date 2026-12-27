#!/system/bin/sh
# GhostLock --exec post-root script for fire-tv (mantis, Fire OS 6.7.1.1).
# Runs as uid 0 with cwd = script dir (/data/local/tmp/gl). Package/component state only;
# no firmware, no bootloader, no persistent root. Idempotent.
R=/data/local/tmp/post_root
mkdir -p "$R" 2>/dev/null
log() { echo "[post] $*"; }

log "start uid=$(id -u) who=$(id | cut -c1-60)"
log "boot_completed=$(getprop sys.boot_completed) incremental=$(getprop ro.build.version.incremental)"
if [ "$(id -u)" != "0" ]; then
  log "FAIL not root"
  exit 10
fi

# --- snapshot BEFORE ---
cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME > "$R/before_resolve.txt" 2>&1
dumpsys package com.amazon.tv.launcher > "$R/before_launcher.txt" 2>&1
dumpsys package com.amazon.firehomestarter > "$R/before_firehomestarter.txt" 2>&1
dumpsys package com.altvos > "$R/before_altvos.txt" 2>&1
pm list packages -d > "$R/before_disabled.txt" 2>&1
log "before_disabled=$(wc -l < "$R/before_disabled.txt")"
log "before_resolve: $(head -n 1 "$R/before_resolve.txt")"

# --- 1. keep OTA wall up (mirror gl_root.c disable_ota; all were already disabled pre-root) ---
pm disable --user 0 com.amazon.device.software.ota
pm clear com.amazon.device.software.ota
pm disable --user 0 com.amazon.device.software.ota.override
# --- 2. keep Fire OS home helpers out of the HOME resolution ---
pm disable --user 0 com.amazon.firehomestarter/.HomeStarterActivity
pm disable --user 0 com.amazon.firehomestarter
# Verified on this build: pm disable-user alone reports "new state: enabled" and does NOT
# disable HomeActivity_vNext; pm disable (root) does and lists it in disabledComponents.
pm disable --user 0 com.amazon.tv.launcher/.ui.HomeActivity_vNext

# --- 3. pin altvOS as preferred HOME (component-level, package altvOS untouched) ---
log "set-home-activity: $(cmd package set-home-activity --user 0 com.altvos/.LauncherActivity 2>&1)"
cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME > "$R/after_resolve.txt" 2>&1
log "after_resolve: $(head -n 1 "$R/after_resolve.txt")"

# --- 4. enabled/disabled state of the touched components/packages ---
dumpsys package com.amazon.tv.launcher > "$R/after_launcher.txt" 2>&1
log "launcher HomeActivity_vNext: $(grep -A3 'HomeActivity_vNext' "$R/after_launcher.txt" | grep -m1 -E 'enabled=')"
log "launcher disabledComponents: $(grep -A3 'disabledComponents:' "$R/after_launcher.txt" | tr '\n' ' ' | cut -c1-220)"
dumpsys package com.amazon.firehomestarter > "$R/after_firehomestarter.txt" 2>&1
log "firehomestarter state: $(grep -m1 -E 'User 0:.*enabled=' "$R/after_firehomestarter.txt")"
log "OTA state: $(dumpsys package com.amazon.device.software.ota | grep -m1 -E 'User 0:.*enabled=')"
log "after_disabled=$(pm list packages -d | wc -l)"

if [ "$(head -n 1 "$R/after_resolve.txt")" != "com.altvos/.LauncherActivity" ] && \
   ! grep -q 'com.altvos/.LauncherActivity' "$R/after_resolve.txt"; then
  log "FAIL resolve did not land on com.altvos/.LauncherActivity"
  exit 11
fi

# --- 5. behavior test: HOME key stays on altvOS ---
am start -W -n com.altvos/.LauncherActivity > "$R/start_altvos.txt" 2>&1
log "start altvos: $(grep -E 'Status:|TotalTime:' "$R/start_altvos.txt" | tr '\n' ' ')"
sleep 4
log "focus before HOME: $(dumpsys window | grep -m1 mCurrentFocus)"
input keyevent KEYCODE_HOME
sleep 2
log "focus after HOME +2s: $(dumpsys window | grep -m1 mCurrentFocus)"
sleep 2
log "focus after HOME +4s: $(dumpsys window | grep -m1 mCurrentFocus)"
sleep 3
log "focus after HOME +7s: $(dumpsys window | grep -m1 mCurrentFocus)"

# --- 6. behavior test: Settings entry point, then return home ---
# android.settings.SETTINGS resolves to com.amazon.tv.launcher.ui.SettingsActivity (priority=100),
# which immediately trampolines back to HOME on this build. MainSettingsActivity opens directly.
am start -W -n com.amazon.tv.launcher/.ui.MainSettingsActivity > "$R/start_settings.txt" 2>&1
sleep 3
log "focus settings: $(dumpsys window | grep -m1 mCurrentFocus)"
input keyevent KEYCODE_BACK
sleep 2
log "focus after settings BACK: $(dumpsys window | grep -m1 mCurrentFocus)"
am start -n com.altvos/.LauncherActivity > /dev/null 2>&1
sleep 3
log "focus after back to altvos: $(dumpsys window | grep -m1 mCurrentFocus)"

screencap -p "$R/after_home.png" 2>/dev/null
chmod -R 777 "$R" 2>/dev/null
sync
log "DONE rc=0"
exit 0
