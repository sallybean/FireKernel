"""Post-insert state check: did the AMS observer run (accessibility_enabled flip),
and does anything in logcat mention gathin / accessibility failures?"""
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


print('== settings now', flush=True)
print(rlong("settings list secure | grep -E 'accessibility_enabled|enabled_accessibility_services|touch_exploration_enabled|accessibility_display'", 30.0).strip(), flush=True)
print('-- raw get enabled:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
print('-- raw get a11y_enabled:', repr(rlong('settings get secure accessibility_enabled', 30.0).strip()), flush=True)

print('== dumpsys accessibility', flush=True)
print(rlong('dumpsys accessibility', 60.0), flush=True)

print('== proc / focus', flush=True)
print('proc:', rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)', flush=True)
print('focus:', rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 30.0).strip(), flush=True)

print('== dumpsys activity services gathin', flush=True)
print(rlong('dumpsys activity services com.gathin.tvhome 2>&1 | head -20', 60.0).strip(), flush=True)

print('== logcat (main, whole buffer) relevant', flush=True)
print(rlong("logcat -d -v time | grep -iE 'AccessibilityManagerService|accessib|gathin|HomeRedirect|Unable to start service.*gathin|bindService.*gathin' | tail -60", 60.0), flush=True)

print('== logcat (crash)', flush=True)
print(rlong('logcat -b crash -d -v time | tail -30', 30.0), flush=True)

print('== write a bogus component then the real one, watching accessibility_enabled', flush=True)
A11Y = 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'
def snap(tag):
    e = rlong('settings get secure enabled_accessibility_services', 30.0).strip()
    a = rlong('settings get secure accessibility_enabled', 30.0).strip()
    print(f'  [{tag}] enabled={e!r} a11y_enabled={a!r}', flush=True)

rlong('logcat -c', 20.0)
snap('pre')
rlong("settings put secure enabled_accessibility_services 'foo/bar'", 30.0)
time.sleep(1.5)
snap('after bogus')
rlong(f"settings put secure enabled_accessibility_services '{A11Y}'", 30.0)
time.sleep(1.5)
snap('after real')
time.sleep(2.0)
snap('after real +2s')
print('dumpsys accessibility:', flush=True)
print(rlong('dumpsys accessibility', 60.0), flush=True)
print('proc:', rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)', flush=True)
print('services:', rlong('dumpsys activity services com.gathin.tvhome 2>&1 | head -20', 60.0).strip(), flush=True)
print('== logcat after writes', flush=True)
print(rlong("logcat -d -v time | grep -iE 'AccessibilityManagerService|accessib|gathin|HomeRedirect|Unable to start service|bind' | grep -v WhisperLink | tail -50", 60.0), flush=True)
print('== system_server lines after writes', flush=True)
print(rlong("logcat -d -v time | grep -E '\\( *623\\)' | grep -iE 'gathin|accessib|service|ActivityManager' | tail -40", 60.0), flush=True)
