"""Probe why AMS does not bind gathin's service: direct startservice, content-update value changes,
accessibility_enabled (which flips to 1 whenever a service is binding or bound)."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

A11Y = 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'
URI = 'content://settings/secure'


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def snap(tag):
    e = rlong('settings get secure enabled_accessibility_services', 30.0).strip()
    a = rlong('settings get secure accessibility_enabled', 30.0).strip()
    print(f'  [{tag}] enabled={e!r} a11y_enabled={a!r}', flush=True)


def logs(tag, pat):
    out = rlong(f"logcat -d -v time | grep -iE '{pat}' | grep -vE 'WhisperLink|MinervaService|client.metrics' | tail -40", 60.0)
    print(f'-- logcat [{tag}]:\n{out.strip()}', flush=True)


print('== 0. pre-state', flush=True)
snap('pre')
print('package services section:', flush=True)
print(rlong("dumpsys package com.gathin.tvhome | sed -n '/Service Resolver Table/,/Receiver Resolver Table/p' | head -30", 60.0).strip(), flush=True)
print('gathin service decl in package dump:', flush=True)
print(rlong("dumpsys package com.gathin.tvhome | grep -n -B2 -A12 'HomeRedirectService' | head -60", 60.0).strip(), flush=True)

print('== 1. direct startservice probe', flush=True)
rlong('logcat -c', 20.0)
print('startservice:', rlong('am startservice -n com.gathin.tvhome/.HomeRedirectService 2>&1', 60.0).strip(), flush=True)
time.sleep(1.5)
logs('startservice', 'gathin|HomeRedirect|start service|Unable to start|Permission Denial|SecurityException|AccessibilityManagerService')
print('dumpsys activity services gathin:', rlong('dumpsys activity services com.gathin.tvhome 2>&1 | head -25', 60.0).strip(), flush=True)
print('proc:', rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)', flush=True)

print('== 2. delete row, insert bogus, then update to real', flush=True)
rlong('logcat -c', 20.0)
print('delete:', rlong(f"content delete --uri {URI} --where \\\"name='enabled_accessibility_services'\\\" 2>&1; echo RC=$?", 30.0).strip(), flush=True)
time.sleep(1.0)
snap('after delete')
print('insert bogus:', rlong(f"content insert --uri {URI} --bind name:s:enabled_accessibility_services --bind value:s:foo/bar 2>&1; echo RC=$?", 30.0).strip(), flush=True)
time.sleep(1.5)
snap('after bogus insert')
logs('bogus insert', 'gathin|HomeRedirect|AccessibilityManagerService|accessib')
print('update to real:', rlong(f"content update --uri {URI} --bind value:s:{A11Y} --where \\\"name='enabled_accessibility_services'\\\" 2>&1; echo RC=$?", 30.0).strip(), flush=True)
time.sleep(1.5)
snap('after real update')
time.sleep(2.5)
snap('after real +2.5s')
print('row:', rlong(f"content query --uri {URI} --where \\\"name='enabled_accessibility_services'\\\"", 30.0).strip(), flush=True)
print('dumpsys accessibility:', rlong('dumpsys accessibility', 60.0).strip(), flush=True)
print('dumpsys activity services gathin:', rlong('dumpsys activity services com.gathin.tvhome 2>&1 | head -25', 60.0).strip(), flush=True)
print('proc:', rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)', flush=True)
logs('real update', 'gathin|HomeRedirect|AccessibilityManagerService|accessib|Unable to start|bind')
print('crash:', rlong('logcat -b crash -d -v time | tail -20', 30.0).strip(), flush=True)
