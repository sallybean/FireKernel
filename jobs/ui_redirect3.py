import os, sys, time
import xml.etree.ElementTree as ET
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')
OUT = '/path/to/firetv/logs'

def conn():
    for a in range(4):
        try:
            dev = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=15.0)
            if dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0):
                return dev
        except Exception as e:
            print('conn fail', a, type(e).__name__, e)
        time.sleep(2)
    sys.exit('adb connect failed')

def run(dev, cmd, t=30.0):
    out = dev.shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

def shot(dev, name):
    run(dev, 'screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png')
    p = os.path.join(OUT, name)
    try:
        dev.pull('/data/local/tmp/shot.png', p)
        print('pulled', name, os.path.getsize(p))
    except Exception as e:
        print('pull failed', name, type(e).__name__, e)

def dump_nodes(dev):
    run(dev, 'rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1; chmod 666 /data/local/tmp/ui.xml 2>/dev/null')
    raw = run(dev, 'cat /data/local/tmp/ui.xml 2>/dev/null')
    i = raw.find('<?xml')
    if i < 0:
        print('  ui dump failed, head:', raw[:150].replace('\n', ' '))
        return []
    try:
        root = ET.fromstring(raw[i:])
    except Exception as e:
        print('  ui parse failed:', e)
        return []
    return [n.attrib for n in root.iter('node')]

def focused_ids(nodes):
    return [a.get('resource-id', '') for a in nodes if a.get('focused') == 'true']

def focus_window(dev):
    return run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip()

dev = conn()
run(dev, 'input keyevent KEYCODE_WAKEUP')
print(run(dev, 'am start -n com.gathin.tvhome/.MainActivity').strip())
time.sleep(2.0)

nodes = dump_nodes(dev)
# Walk to btnSettings: UP to top bar, then RIGHT until there.
for step in range(6):
    ids = focused_ids(nodes)
    print('step', step, 'focused:', ids)
    if any('btnSettings' in i for i in ids):
        break
    key = 'KEYCODE_DPAD_UP' if step == 0 else 'KEYCODE_DPAD_RIGHT'
    run(dev, f'input keyevent {key}')
    time.sleep(0.5)
    nodes = dump_nodes(dev)

if any('btnSettings' in i for i in focused_ids(nodes)):
    print('== on btnSettings, sending KEYCODE_MENU')
    run(dev, 'input keyevent KEYCODE_MENU')
    time.sleep(1.0)
    shot(dev, 'ui_menu.png')
    nodes = dump_nodes(dev)
    texts = [(a.get('resource-id', ''), a.get('text', ''), a.get('content-desc', '')) for a in nodes]
    for t in texts:
        if any(t):
            print('  node:', t)
    joined = ' '.join(x for t in texts for x in t)
    if 'Use This Home Screen' in joined:
        print('== pressing OK on Use This Home Screen')
        run(dev, 'input keyevent KEYCODE_DPAD_CENTER')
        time.sleep(1.2)
    else:
        print('menu item text not found')
else:
    print('never reached btnSettings; focused:', focused_ids(nodes))

time.sleep(0.8)
print('== settings after')
print('enabled_accessibility_services:', repr(run(dev, 'settings get secure enabled_accessibility_services')))
print('accessibility_enabled:', repr(run(dev, 'settings get secure accessibility_enabled')))
print(run(dev, 'dumpsys accessibility | head -25'))
shot(dev, 'ui_after_toggle.png')

print('== HOME key test')
run(dev, 'input keyevent KEYCODE_HOME')
time.sleep(2.0)
print('focus after HOME:', focus_window(dev))
print('a11y svc:', repr(run(dev, 'settings get secure enabled_accessibility_services')))
shot(dev, 'ui_after_home.png')
print('logcat HomeRedirect:')
print(run(dev, "logcat -d -t 500 | grep -iE 'HomeRedirect|gathin|AccessibilityManagerService' | tail -20"))
dev.close()
