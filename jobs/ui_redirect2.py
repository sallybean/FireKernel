import os, sys, time, re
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

def dump_ui(dev):
    run(dev, 'rm -f /data/local/tmp/ui.xml; uiautomator dump /data/local/tmp/ui.xml >/dev/null 2>&1; chmod 666 /data/local/tmp/ui.xml 2>/dev/null')
    raw = run(dev, 'cat /data/local/tmp/ui.xml 2>/dev/null')
    return raw

def parse(raw):
    i = raw.find('<?xml')
    if i < 0:
        return None, []
    xml = raw[i:]
    try:
        root = ET.fromstring(xml)
    except Exception as e:
        return None, []
    nodes = []
    for n in root.iter('node'):
        a = n.attrib
        nodes.append(a)
    focused = [a for a in nodes if a.get('focused') == 'true']
    return focused, nodes

def focus_desc(dev):
    raw = dump_ui(dev)
    focused, nodes = parse(raw)
    if focused is None:
        print('  (ui dump failed) raw head:', raw[:200].replace('\n', ' '))
        return None, []
    desc = []
    for a in focused:
        desc.append((a.get('resource-id', ''), a.get('text', ''), a.get('content-desc', ''), a.get('class', '')))
    print('  focused:', desc)
    return focused, nodes

dev = conn()
run(dev, 'input keyevent KEYCODE_WAKEUP')
print('== launch tvhome')
print(run(dev, 'am start -n com.gathin.tvhome/.MainActivity').strip())
time.sleep(2.5)
print('focus window:', run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())

print('== initial focus')
f, nodes = focus_desc(dev)
shot(dev, 'ui_a.png')
print('  node count:', len(nodes))
texts = [(a.get('resource-id', ''), a.get('text', '') or a.get('content-desc', '')) for a in nodes if (a.get('text') or a.get('content-desc')) and a.get('package', '').startswith('com.gathin')]
print('  tvhome nodes:', texts[:40])

# Move focus up to the top bar if we are on a tile.
for step in range(4):
    if not f:
        break
    ids = ' '.join(a.get('resource-id', '') for a in f)
    if 'btnSettings' in ids or 'btnInputs' in ids or 'btnWifi' in ids:
        print('  top bar reached at step', step)
        break
    print('  sending DPAD_UP, step', step)
    run(dev, 'input keyevent KEYCODE_DPAD_UP')
    time.sleep(0.6)
    f, nodes = focus_desc(dev)

shot(dev, 'ui_b.png')
if f:
    ids = ' '.join(a.get('resource-id', '') for a in f)
    if 'btnSettings' in ids:
        print('== sending KEYCODE_MENU on btnSettings')
        run(dev, 'input keyevent KEYCODE_MENU')
        time.sleep(1.0)
        shot(dev, 'ui_c.png')
        f2, nodes2 = focus_desc(dev)
        menu_texts = [(a.get('resource-id', ''), a.get('text', '') or a.get('content-desc', '')) for a in nodes2 if (a.get('text') or a.get('content-desc'))]
        print('  all texts:', menu_texts[:40])
        joined = ' '.join(t[1] for t in menu_texts)
        if 'Use This Home Screen' in joined:
            print('== activating menu item with DPAD_CENTER')
            run(dev, 'input keyevent KEYCODE_DPAD_CENTER')
            time.sleep(1.0)
        else:
            print('  menu item not found in texts')
    else:
        print('== could not land on btnSettings; focused:', ids)

time.sleep(1.0)
print('== settings after')
print('enabled_accessibility_services:', repr(run(dev, 'settings get secure enabled_accessibility_services')))
print('accessibility_enabled:', repr(run(dev, 'settings get secure accessibility_enabled')))
print(run(dev, 'dumpsys accessibility | head -12'))
shot(dev, 'ui_d.png')
print('focus window end:', run(dev, 'dumpsys window | grep -E "mCurrentFocus" | head -2').strip())
dev.close()
