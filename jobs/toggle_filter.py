"""Toggle 'Use This Home Screen' from gathin's own UI on the filter build and watch what AMS does:
settings values, dumpsys accessibility, logcat around the toggle (A11yAuthorizer / SELinux / binds),
then send HOME and see whether the filter consumes it (no Amazon home start, altvOS focused fast)."""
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


def a11y(tag):
    out = rlong('dumpsys accessibility | head -25', 60.0)
    print(f'--- dumpsys accessibility [{tag}]\n{out}', flush=True)


def focus_window():
    return rlong('dumpsys window | grep -E "mCurrentFocus" | head -2', 60.0).strip()


def logs(tag, pat, n=80):
    out = rlong(
        f"logcat -d -v time | grep -iE '{pat}' | grep -vE 'WhisperLink|MinervaService|client.metrics|RendererNode|AppStateReporter|AlexaFocus' | tail -{n}",
        90.0,
    )
    print(f'--- logcat [{tag}]\n{out}', flush=True)


print('== before', flush=True)
rlong('input keyevent KEYCODE_WAKEUP', 30.0)
state('pre')
a11y('pre')
print('focus:', focus_window(), flush=True)

rlong('logcat -c', 30.0)
print(rlong('am start -n com.gathin.tvhome/.MainActivity', 60.0).strip(), flush=True)
time.sleep(2.5)

ns = nodes()
for step in range(6):
    ids = focused(ns)
    print('step', step, 'focused:', ids, flush=True)
    if any('btnSettings' in i for i in ids):
        break
    key = 'KEYCODE_DPAD_UP' if step == 0 else 'KEYCODE_DPAD_RIGHT'
    rlong(f'input keyevent {key}', 30.0)
    time.sleep(0.6)
    ns = nodes()

if not any('btnSettings' in i for i in focused(ns)):
    print('never reached btnSettings; focused:', focused(ns), flush=True)
else:
    print('== on btnSettings, sending KEYCODE_MENU', flush=True)
    rlong('input keyevent KEYCODE_MENU', 30.0)
    time.sleep(1.0)
    ns = nodes()
    texts = [(a.get('resource-id', ''), a.get('text', ''), a.get('content-desc', '')) for a in ns]
    for t in texts:
        if any(t):
            print('  node:', t, flush=True)
    joined = ' '.join(x for t in texts for x in t)
    if 'Use This Home Screen' in joined or 'Use Amazon Home' in joined or 'Home Screen' in joined:
        print('== pressing OK on menu row', flush=True)
        rlong('input keyevent KEYCODE_DPAD_CENTER', 30.0)
        t0 = time.time()
        for k in range(8):
            time.sleep(0.5)
            state(f'+{(time.time() - t0):.1f}s')
            a11y(f'+{(time.time() - t0):.1f}s')
    else:
        print('menu item text not found', flush=True)

shot('toggle_filter_after.png')
logs('toggle', 'A11yAuthorizer|SELinux|AccessibilityManagerService|HomeRedirect|gathin|amazon_policies', 120)

print('== HOME test', flush=True)
rlong('logcat -c', 30.0)
t0 = time.time()
rlong('input keyevent KEYCODE_HOME', 30.0)
for k in range(6):
    time.sleep(0.4)
    print(f'[+{(time.time() - t0):.1f}s] focus: {focus_window()}', flush=True)
shot('toggle_filter_home.png')
state('post-home')
a11y('post-home')
logs('home', 'HomeRedirect|ActivityManager|SELinux|A11yAuthorizer|AccessibilityManagerService|KEYCODE_HOME|amazon.tv.launcher', 120)
