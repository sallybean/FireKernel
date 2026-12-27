"""Re-arm the gathin a11y service cleanly, capture full AccessibilityManagerService state and logs."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


print('== before: full dumpsys accessibility', flush=True)
print(rlong('dumpsys accessibility', 60.0), flush=True)

print('== re-arm cleanly', flush=True)
rlong('logcat -c', 20.0)
rlong("settings put secure enabled_accessibility_services ''", 30.0)
rlong('settings put secure accessibility_enabled 0', 30.0)
time.sleep(2.0)
print('after off:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), repr(rlong('settings get secure accessibility_enabled', 30.0).strip()), flush=True)
rlong("settings put secure enabled_accessibility_services 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'", 30.0)
rlong('settings put secure accessibility_enabled 1', 30.0)
time.sleep(4.0)
print('after on:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), repr(rlong('settings get secure accessibility_enabled', 30.0).strip()), flush=True)

print('== settings in provider', flush=True)
print(rlong('content query --uri content://settings/secure --where "name=\'enabled_accessibility_services\'"', 30.0))
print(rlong('content query --uri content://settings/secure --where "name=\'accessibility_enabled\'"', 30.0))

print('== processes', flush=True)
print(rlong("ps | grep -E 'gathin|altvos' | grep -v grep", 30.0).strip(), flush=True)

print('== logcat since re-arm (gathin/a11y/accessibility/ActivityManager start proc/bind)', flush=True)
print(rlong("logcat -d -v time | grep -iE 'gathin|HomeRedirect|AccessibilityManagerService|accessibilityservice|Start proc|Unable to start service|bindService|Binder' | tail -120", 60.0), flush=True)

print('== full dumpsys accessibility after', flush=True)
print(rlong('dumpsys accessibility', 60.0), flush=True)

print('== package gathin user state', flush=True)
print(rlong("dumpsys package com.gathin.tvhome | grep -nE 'HomeRedirect|enabled=|stopped=|hidden=|installed=|versionCode|User 0|disabledComponents|ACCESSIBILITY' | head -30", 30.0), flush=True)

print('== crash', flush=True)
print(rlong('logcat -b crash -d -v time | tail -30', 30.0), flush=True)
