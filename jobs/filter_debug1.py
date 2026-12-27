"""Collect accessibility / package / logcat state without clearing buffers."""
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


print('== settings')
print('enabled:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()))
print('accessibility_enabled:', repr(rlong('settings get secure accessibility_enabled', 30.0).strip()))

print('== dumpsys accessibility head')
print(rlong('dumpsys accessibility | head -80', 60.0))

print('== dumpsys accessibility grep')
print(rlong("dumpsys accessibility | grep -n -iE 'gathin|HomeRedirect|filter|capabilit' | head -40", 60.0))

print('== dumpsys package gathin')
print(rlong("dumpsys package com.gathin.tvhome | grep -E 'enabled=|stopped=|versionCode|codePath|WRITE_SECURE|HomeRedirectService|User 0' | head -30", 60.0))

print('== processes')
print(rlong("ps | grep -E 'gathin|altvos' | grep -v grep", 30.0))

print('== logcat gathin/a11y/accessibility')
print(rlong("logcat -d -v time | grep -iE 'gathin|HomeRedirect|AccessibilityManagerService|accessibilityservice|could not bind|Unable to start service.*accessibility' | tail -80", 60.0))

print('== logcat 08:20:39-08:20:41')
print(rlong("logcat -d -v time | grep -E '^12-26 08:20:(39|40|41)' | head -120", 60.0))

print('== crash')
print(rlong('logcat -b crash -d -v time | tail -30', 60.0))
