"""Watch whether the a11y observer reacts to content delete/insert and whether the service binds."""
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


def row():
    return rlong('content query --uri content://settings/secure --where "name=\'enabled_accessibility_services\'"', 30.0).strip() or '(none)'


def a11y():
    return rlong('dumpsys accessibility', 60.0).strip()


def proc():
    return rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)'


print('== 0. state', flush=True)
print('row:', row(), flush=True)
print('proc:', proc(), flush=True)
print(a11y(), flush=True)
print('query-services:', flush=True)
print(rlong('cmd package query-services --brief -a android.accessibilityservice.AccessibilityService 2>&1 | head -30', 60.0).strip(), flush=True)
print('dumpsys activity services gathin:', flush=True)
print(rlong('dumpsys activity services com.gathin.tvhome 2>&1 | head -20', 60.0).strip(), flush=True)

print('== 1. logcat clear, delete row, watch', flush=True)
rlong('logcat -c', 20.0)
print('delete:', rlong("content delete --uri content://settings/secure --where \"name='enabled_accessibility_services'\" 2>&1; echo RC=$?", 30.0).strip(), flush=True)
time.sleep(1.5)
print('row after delete:', row(), flush=True)
print('a11y after delete:', a11y(), flush=True)

print('== 2. insert row, watch', flush=True)
rlong('logcat -c', 20.0)
print('insert:', rlong(f"content insert --uri content://settings/secure --bind name:s:enabled_accessibility_services --bind value:s:{A11Y} 2>&1; echo RC=$?", 30.0).strip(), flush=True)
for i in range(6):
    time.sleep(0.7)
    print(f'  t+{(i+1)*0.7:.1f}s row: {row()}  proc: {proc().splitlines()[0] if proc() != "(none)" else "(none)"}', flush=True)
print('a11y after insert:', a11y(), flush=True)
print('dumpsys activity services gathin:', flush=True)
print(rlong('dumpsys activity services com.gathin.tvhome 2>&1 | head -30', 60.0).strip(), flush=True)

print('== 3. logcat after insert: a11y/bind/gathin', flush=True)
print(rlong("logcat -d -v time | grep -iE 'accessib|gathin|HomeRedirect|bindService|Unable to bind|service.*bind' | tail -60", 60.0), flush=True)

print('== 4. logcat after insert: system_server lines', flush=True)
print(rlong("logcat -d -v time | grep -E '\\( *623\\)' | tail -80", 60.0), flush=True)

print('== 5. try force-stop + restart gathin via am start', flush=True)
rlong('logcat -c', 20.0)
rlong('am force-stop com.gathin.tvhome', 30.0)
time.sleep(0.5)
print('row after force-stop:', row(), flush=True)
print(rlong('am start -n com.gathin.tvhome/.MainActivity 2>&1', 60.0).strip(), flush=True)
time.sleep(2.5)
print('proc:', proc(), flush=True)
print('row:', row(), flush=True)
print('a11y:', a11y(), flush=True)
print(rlong("logcat -d -v time | grep -iE 'accessib|gathin|HomeRedirect|bind' | tail -40", 60.0), flush=True)
