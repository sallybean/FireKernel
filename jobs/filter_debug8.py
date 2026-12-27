"""Write the real a11y component the way that works (content insert), then check whether
AMS actually binds gathin's service (capabilities / bound services / A11yAuthorizer / avc)."""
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
    out = rlong(
        f"logcat -d -v time | grep -iE '{pat}' | grep -vE 'WhisperLink|MinervaService|client.metrics' | tail -50",
        60.0,
    )
    print(f'-- logcat [{tag}]:\n{out.strip()}', flush=True)


print('== 0. pre-state', flush=True)
snap('pre')
print(rlong('content query --uri content://settings/secure --where "name=enabled_accessibility_services" 2>&1; echo RC=$?', 30.0).strip(), flush=True)

print('== 1. clear logcat + delete setting row', flush=True)
rlong('logcat -c', 20.0)
print('delete:', rlong('settings delete secure enabled_accessibility_services 2>&1; echo RC=$?', 30.0).strip(), flush=True)
time.sleep(1.0)
snap('after delete')
print(rlong('content query --uri content://settings/secure --where "name=enabled_accessibility_services" 2>&1; echo RC=$?', 30.0).strip(), flush=True)
print('a11y after delete:', rlong('dumpsys accessibility | grep -A3 "User state"', 30.0).strip(), flush=True)

print('== 2. insert real component via content insert', flush=True)
cmd = (
    'content insert --uri ' + URI +
    ' --bind name:s:enabled_accessibility_services' +
    ' --bind value:s:' + A11Y + ' 2>&1; echo RC=$?'
)
print('insert:', rlong(cmd, 30.0).strip(), flush=True)
for i in range(6):
    time.sleep(0.5)
    e = rlong('settings get secure enabled_accessibility_services', 30.0).strip()
    a = rlong('settings get secure accessibility_enabled', 30.0).strip()
    print(f'  [+{0.5 * (i + 1):.1f}s] enabled={e!r} a11y_enabled={a!r}', flush=True)

print('== 3. state', flush=True)
print('row:', rlong('content query --uri content://settings/secure --where "name=enabled_accessibility_services" 2>&1', 30.0).strip(), flush=True)
print('dumpsys accessibility:', flush=True)
print(rlong('dumpsys accessibility', 60.0).strip(), flush=True)
print('dumpsys activity services gathin:', flush=True)
print(rlong('dumpsys activity services com.gathin.tvhome 2>&1 | head -30', 60.0).strip(), flush=True)
print('proc:', rlong("ps | grep gathin | grep -v grep", 30.0).strip() or '(none)', flush=True)

print('== 4. logcat', flush=True)
logs('post-insert', 'A11yAuthorizer|AccessibilityManagerService|gathin|HomeRedirect|amazon_policies|avc:')
print('== 5. system_server tail', flush=True)
print(rlong("logcat -d -v time | grep -E '\\( *623\\)' | tail -40", 60.0).strip(), flush=True)
print('== 6. crash', flush=True)
print(rlong('logcat -b crash -d -v time | tail -20', 30.0).strip(), flush=True)
