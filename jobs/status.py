import os, sys, time
from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IP = os.environ.get('FIRE_TV_IP', '192.168.1.50')
PORT = int(os.environ.get('FIRE_TV_PORT', '5555'))
KEY = os.path.expanduser('~/.android/adbkey')

last = None
for attempt in range(3):
    try:
        dev = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=5.0)
        ok = dev.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=15.0, read_timeout_s=15.0)
        if ok:
            break
        last = 'connect returned False'
    except Exception as e:
        last = f'{type(e).__name__}: {e}'
    time.sleep(2)
else:
    print('ADB CONNECT FAILED:', last)
    sys.exit(2)

def run(cmd):
    out = dev.shell(cmd, read_timeout_s=30.0, timeout_s=60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out

cmds = [
    ('model', 'getprop ro.product.model'),
    ('tmp_apk', 'ls -la /data/local/tmp/ 2>&1'),
    ('tvhome_pkg', 'pm list packages | grep gathin'),
    ('tvhome_path', 'pm path com.gathin.tvhome'),
    ('disabled', 'pm list packages -d'),
    ('a11y_svc', 'settings get secure enabled_accessibility_services'),
    ('a11y_on', 'settings get secure accessibility_enabled'),
    ('screensaver', 'settings get secure screensaver_components'),
    ('home_activity', 'dumpsys activity activities | grep -E "mResumedActivity|mFocusedActivity" | head -5'),
    ('wake', 'dumpsys power | grep -E "mWakefulness=|mScreenOn" | head -5'),
    ('top', 'dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -5'),
]
for name, cmd in cmds:
    try:
        print(f'===== {name}: {cmd}')
        print(run(cmd).rstrip())
    except Exception as e:
        print(f'===== {name}: ERR {type(e).__name__}: {e}')
try:
    dev.close()
except Exception:
    pass
