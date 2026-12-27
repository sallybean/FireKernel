#!/usr/bin/env python3
"""Pull read-only backup data from the Fire TV over adb-shell."""
import os, sys, json, time, hashlib

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.abspath(__file__))
IP = os.environ.get('FIRE_TV_IP', sys.argv[1] if len(sys.argv) > 1 else '192.168.1.50')
PORT = int(os.environ.get('FIRE_TV_PORT', '5555'))
OUT = os.environ.get('FIRE_TV_BACKUP', sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'backup'))
KEY = os.path.expanduser('~/.android/adbkey')
os.makedirs(OUT, exist_ok=True)

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

dev = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=5.0)
ok = dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=15.0, read_timeout_s=15.0)
if not ok:
    raise SystemExit('adb connect failed')

def run(cmd):
    out = dev.shell(cmd, read_timeout_s=30.0, timeout_s=60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

def save(name, text):
    path = os.path.join(OUT, name)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text if text.endswith('\n') else text + '\n')
    return path

cmds = [
    ('packages.txt', 'pm list packages'),
    ('packages_full.txt', 'pm list packages -f'),
    ('packages_enabled.txt', 'pm list packages -e'),
    ('packages_thirdparty.txt', 'pm list packages -3'),
    ('packages_disabled.txt', 'pm list packages -d'),
    ('packages_uninstalled.txt', 'pm list packages -u'),
    ('getprop.txt', 'getprop'),
    ('settings_system.txt', 'settings list system'),
    ('settings_secure.txt', 'settings list secure'),
    ('settings_global.txt', 'settings list global'),
    ('users.txt', 'pm list users'),
    ('wm.txt', 'wm size; wm density'),
]

log = []
for name, cmd in cmds:
    try:
        text = run(cmd)
        path = save(name, text)
        n = len(text.splitlines())
        h = hashlib.md5(text.encode()).hexdigest()
        log.append({'file': name, 'cmd': cmd, 'lines': n, 'md5': h, 'ok': True})
        print(f'OK   {name:26s} {n:5d} lines  md5={h}')
    except Exception as e:
        log.append({'file': name, 'cmd': cmd, 'ok': False, 'error': f'{type(e).__name__}: {e}'})
        print(f'FAIL {name:26s} {type(e).__name__}: {e}')

meta = {
    'captured_at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
    'ip': IP,
    'serial': run('getprop ro.serialno').strip(),
    'model': run('getprop ro.product.model').strip(),
    'device': run('getprop ro.product.device').strip(),
    'manufacturer': run('getprop ro.product.manufacturer').strip(),
    'android_release': run('getprop ro.build.version.release').strip(),
    'fireos_build': run('getprop ro.build.version.incremental').strip(),
    'display_id': run('getprop ro.build.display.id').strip(),
    'adb_enabled': run('settings get global adb_enabled').strip(),
    'files': log,
}
with open(os.path.join(OUT, 'meta.json'), 'w') as f:
    json.dump(meta, f, indent=2)

# keep a pristine baseline copy of the disabled-package list
if not os.path.exists(os.path.join(OUT, 'packages_disabled.baseline.txt')):
    with open(os.path.join(OUT, 'packages_disabled.txt')) as src, open(os.path.join(OUT, 'packages_disabled.baseline.txt'), 'w') as dst:
        dst.write(src.read())

# state file: packages disabled by us (starts empty; append as we change things)
state = os.path.join(OUT, 'disabled_by_me.txt')
if not os.path.exists(state):
    open(state, 'w').close()

print('metadata:', json.dumps({k: v for k, v in meta.items() if k != 'files'}, indent=2))
dev.close()
