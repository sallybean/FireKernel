"""Diagnose why the gathin accessibility service is not bound after the filter build."""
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


print('== 1. settings write/delete test', flush=True)
print('get before:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
print('put empty ->', repr(rlong("settings put secure enabled_accessibility_services ''", 30.0).strip()), flush=True)
print('get right after put empty:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
print('delete ->', repr(rlong('settings delete secure enabled_accessibility_services', 30.0).strip()), flush=True)
print('get after delete:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
time.sleep(1.5)
print('get after delete +1.5s:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
print('a11y_enabled after delete:', repr(rlong('settings get secure accessibility_enabled', 30.0).strip()), flush=True)

print('== 2. re-enable and watch', flush=True)
rlong('logcat -c', 20.0)
rlong("settings put secure enabled_accessibility_services 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'", 30.0)
rlong('settings put secure accessibility_enabled 1', 30.0)
for i in range(4):
    time.sleep(1.0)
    print(f'  t+{i+1}s enabled:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()),
          'acc_enabled:', repr(rlong('settings get secure accessibility_enabled', 30.0).strip()), flush=True)

print('== 3. logcat (everything accessibility-ish, last 100)', flush=True)
print(rlong("logcat -d -v time | grep -iE 'accessib|gathin|HomeRedirect' | tail -100", 60.0), flush=True)

print('== 4. full dumpsys accessibility', flush=True)
print(rlong('dumpsys accessibility', 60.0), flush=True)

print('== 5. dumpsys activity services gathin', flush=True)
print(rlong("dumpsys activity services com.gathin.tvhome | head -60", 60.0), flush=True)

print('== 6. dumpsys package gathin service section', flush=True)
out = rlong('dumpsys package com.gathin.tvhome', 60.0)
idx = out.find('Service Resolver Table')
print(out[idx:idx + 1200] if idx >= 0 else out[:1500], flush=True)
j = out.find('HomeRedirectService')
print('--- around service declaration ---', flush=True)
print(out[max(0, j - 400):j + 600], flush=True)

print('== 7. logcat: boot-time accessibility lines (history)', flush=True)
print(rlong("logcat -d -v time | grep -iE 'AccessibilityManagerService|AccessibilityServiceConnection|accessibilityservice' | tail -40", 60.0), flush=True)

print('== 8. processes', flush=True)
print(rlong("ps | grep -E 'gathin|altvos' | grep -v grep", 30.0), flush=True)

print('== 9. crash buffer', flush=True)
print(rlong('logcat -b crash -d -v time | tail -20', 30.0), flush=True)
