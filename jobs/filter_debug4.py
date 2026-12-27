"""Diagnose why `settings put secure enabled_accessibility_services` does not stick
and why the gathin a11y service does not bind after the filter build."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

A11Y = 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def get_a11y():
    return repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip())


print('== 0. state before', flush=True)
print('enabled:', get_a11y(), flush=True)
print('accessibility_enabled:', repr(rlong('settings get secure accessibility_enabled', 30.0).strip()), flush=True)
print('installed key row:', rlong('content query --uri content://settings/secure --where "name=\'enabled_accessibility_services\'"', 30.0).strip() or '(none)', flush=True)
print('gathin proc:', rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)', flush=True)
print('gathin pkg state:', rlong("dumpsys package com.gathin.tvhome | grep -E 'User 0:|enabledComponents|disabledComponents|stopped=' | head -5", 30.0).strip(), flush=True)
print('shell perms:', rlong("dumpsys package com.android.shell | grep -iE 'WRITE_SECURE_SETTINGS' | head -5", 30.0).strip() or '(not found in shell pkg)', flush=True)

print('== 1. logcat tail BEFORE write (a11y/gathin/settings)', flush=True)
print(rlong("logcat -d -v time -t 800 | grep -iE 'AccessibilityManagerService|gathin|HomeRedirect|SettingsProvider|enabled_accessibility' | tail -40", 60.0), flush=True)

print('== 2. clear logcat, write with stderr capture', flush=True)
rlong('logcat -c', 20.0)
print('put(stderr merged):', repr(rlong(f"settings put secure enabled_accessibility_services {A11Y} 2>&1; echo RC=$?", 30.0).strip()), flush=True)
print('get immediately:', get_a11y(), flush=True)
time.sleep(0.5)
print('get +0.5s:', get_a11y(), flush=True)
time.sleep(1.0)
print('get +1.5s:', get_a11y(), flush=True)
print('row +1.5s:', rlong('content query --uri content://settings/secure --where "name=\'enabled_accessibility_services\'"', 30.0).strip() or '(none)', flush=True)

print('== 3. logcat after write', flush=True)
print(rlong("logcat -d -v time | grep -iE 'AccessibilityManagerService|gathin|HomeRedirect|SettingsProvider|SettingsCmd|enabled_accessibility|am_force|am_proc|am_kill|force' | tail -60", 60.0), flush=True)

print('== 4. logcat events around write', flush=True)
print(rlong("logcat -b events -d -v time | grep -iE 'am_force|am_proc|am_kill|am_proc_died|am_proc_start|am_crash|settings' | tail -40", 60.0), flush=True)

print('== 5. write via content insert', flush=True)
print(rlong(f"content insert --uri content://settings/secure --bind name:s:enabled_accessibility_services --bind value:s:{A11Y} 2>&1; echo RC=$?", 30.0).strip(), flush=True)
print('get after insert:', get_a11y(), flush=True)
time.sleep(0.5)
print('get +0.5s:', get_a11y(), flush=True)

print('== 6. write via app itself? launch gathin MainActivity', flush=True)
print(rlong('am start -n com.gathin.tvhome/.MainActivity 2>&1', 60.0).strip(), flush=True)
time.sleep(2.0)
print('gathin proc:', rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)', flush=True)
print('focus:', rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 30.0).strip(), flush=True)
print(rlong("logcat -d -v time | grep -iE 'gathin|HomeRedirect|AccessibilityManagerService|ActivityManager.*com.gathin' | tail -30", 60.0), flush=True)

print('== 7. full accessibility dumpsys', flush=True)
print(rlong('dumpsys accessibility', 60.0), flush=True)

print('== 8. package service dump', flush=True)
print(rlong("dumpsys package com.gathin.tvhome | grep -nE 'HomeRedirect|AccessibilityService|enabled=|stopped=|versionCode|User 0|granted=' | head -40", 30.0), flush=True)
