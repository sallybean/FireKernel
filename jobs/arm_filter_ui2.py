"""Final repro of the 22:29 bind: pre-state accessibility_enabled=1 with empty setting,
then toggle gathin ON from its own UI and judge bind from dumpsys services (not the setting string).
"""
import os
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base


def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def shot(name):
    rlong('screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png', 60.0)
    p = os.path.join('/path/to/firetv/logs', name)
    try:
        base.ensure().pull('/data/local/tmp/shot.png', p)
        print('pulled', name, os.path.getsize(p), flush=True)
    except Exception as e:
        print('pull failed', name, type(e).__name__, e, flush=True)


def nodes():
    rlong('rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1; chmod 666 /data/local/tmp/ui.xml 2>/dev/null', 30.0)
    raw = rlong('cat /data/local/tmp/ui.xml 2>/dev/null', 30.0)
    i = raw.find('<?xml')
    if i < 0:
        print('  ui dump failed, head:', raw[:150].replace('\n', ' '), flush=True)
        return []
    try:
        root = ET.fromstring(raw[i:])
    except Exception as e:
        print('  ui parse failed:', e, flush=True)
        return []
    return [n.attrib for n in root.iter('node')]


def focused(ns):
    return [a.get('resource-id', '') for a in ns if a.get('focused') == 'true']


def state(tag):
    e = rlong('settings get secure enabled_accessibility_services', 30.0).strip()
    a = rlong('settings get secure accessibility_enabled', 30.0).strip()
    print(f'[{tag}] enabled={e!r} a11y_enabled={a!r}', flush=True)
    return e, a


def a11y(tag):
    out = rlong('dumpsys accessibility | head -25', 60.0)
    print(f'--- dumpsys accessibility [{tag}]\n{out}', flush=True)
    return out


def services_bound(dump):
    # dumpsys prints "services:{}]" when nothing is bound, "services:{Service[...]}" when bound.
    for line in dump.splitlines():
        if 'services:' in line:
            return 'services:{}' not in line.replace(' ', '')
    return False


def focus_window():
    return rlong('dumpsys window | grep -E "mCurrentFocus" | head -2', 60.0).strip()


def logs(tag, pat, n=160):
    out = rlong(
        f"logcat -d -v time | grep -iE '{pat}' | grep -vE 'WhisperLink|MinervaService|client.metrics|RendererNode|AppStateReporter|AlexaFocus' | tail -{n}",
        90.0,
    )
    print(f'--- logcat [{tag}]\n{out}', flush=True)


print('== installed builds', flush=True)
print(rlong('dumpsys package com.gathin.tvhome | grep -E "versionCode|versionName|lastUpdateTime|userId=|seinfo|signatures" | head -12', 30.0).strip(), flush=True)
print(rlong('md5sum /data/app/com.gathin.tvhome-2/base.apk; pm path com.gathin.tvhome', 30.0).strip(), flush=True)
print(rlong('dumpsys package com.altvos | grep -E "versionCode|versionName|lastUpdateTime|userId=" | head -8', 30.0).strip(), flush=True)

print('== 0. current state', flush=True)
state('current')
a11y('current')
print('focus:', focus_window(), flush=True)

print('== 1. exact 22:21 pre-state: empty setting + accessibility_enabled=1', flush=True)
rlong('input keyevent KEYCODE_WAKEUP', 30.0)
print('delete:', rlong('settings delete secure enabled_accessibility_services 2>&1; echo RC=$?', 30.0).strip(), flush=True)
print('a11y on:', rlong('settings put secure accessibility_enabled 1 2>&1; echo RC=$?', 30.0).strip(), flush=True)
time.sleep(0.8)
state('pre-clean')
a11y('pre-clean')
print('focus:', focus_window(), flush=True)

print('== 2. open gathin MainActivity, walk to btnSettings', flush=True)
rlong('logcat -c', 30.0)
print(rlong('am start -n com.gathin.tvhome/.MainActivity 2>&1', 60.0).strip(), flush=True)
time.sleep(2.5)

ns = nodes()
for step in range(7):
    ids = focused(ns)
    print('step', step, 'focused:', ids, flush=True)
    if any('btnSettings' in i for i in ids):
        break
    key = 'KEYCODE_DPAD_UP' if step == 0 else 'KEYCODE_DPAD_RIGHT'
    rlong(f'input keyevent {key}', 30.0)
    time.sleep(0.6)
    ns = nodes()

if not any('btnSettings' in i for i in focused(ns)):
    print('ABORT: never reached btnSettings; focused:', focused(ns), flush=True)
    sys.exit(3)

print('== 3. MENU -> assert row', flush=True)
rlong('input keyevent KEYCODE_MENU', 30.0)
time.sleep(1.0)
ns = nodes()
texts = [(a.get('resource-id', ''), a.get('text', ''), a.get('content-desc', '')) for a in ns]
for t in texts:
    if any(t):
        print('  node:', t, flush=True)
joined = ' '.join(x for t in texts for x in t)
if 'Use This Home Screen' not in joined or 'Use Amazon Home Screen' in joined:
    print('ABORT: menu not in ON direction (expected Use This Home Screen)', flush=True)
    shot('arm_filter_ui2_badmenu.png')
    sys.exit(4)
print('== menu row reads Use This Home Screen, pressing OK', flush=True)

rlong('logcat -c', 30.0)
rlong('input keyevent KEYCODE_DPAD_CENTER', 30.0)
t0 = time.time()
bound = False
for k in range(12):
    time.sleep(0.5)
    e, a = state(f'+{(time.time() - t0):.1f}s')
    dump = a11y(f'+{(time.time() - t0):.1f}s')
    if services_bound(dump):
        bound = True
        print(f'== BOUND at +{(time.time() - t0):.1f}s', flush=True)
        break
shot('arm_filter_ui2_after.png')
logs('toggle', 'A11yAuthorizer|SELinux|amazon_policies|AccessibilityManagerService|HomeRedirect|gathin|FATAL|AndroidRuntime', 160)

if bound:
    print('== BOUND -> HOME test', flush=True)
    rlong('logcat -c', 30.0)
    t0 = time.time()
    rlong('input keyevent KEYCODE_HOME', 30.0)
    for k in range(10):
        time.sleep(0.3)
        print(f'[+{(time.time() - t0):.1f}s] focus: {focus_window()}', flush=True)
    shot('arm_filter_ui2_home.png')
    state('post-home')
    a11y('post-home')
    logs('home', 'HomeRedirect|ActivityManager|SELinux|A11yAuthorizer|AccessibilityManagerService|amazon.tv.launcher|altvos|Displayed|START u0|stopAppSwitches|app switch', 200)
else:
    print('== NOT BOUND after 6s (services:{}); skipping HOME test', flush=True)
    shot('arm_filter_ui2_unbound.png')
    print('== cleanup: delete setting, accessibility_enabled=0', flush=True)
    print('delete:', rlong('settings delete secure enabled_accessibility_services 2>&1; echo RC=$?', 30.0).strip(), flush=True)
    print('a11y off:', rlong('settings put secure accessibility_enabled 0 2>&1; echo RC=$?', 30.0).strip(), flush=True)
    time.sleep(0.5)
    state('cleanup')
    a11y('cleanup')

print('== done', flush=True)
