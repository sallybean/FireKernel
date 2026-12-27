"""Push DNS Shield APK in atomic base64 parts, install, launch, and screenshot."""
import base64
import hashlib
import os
import sys
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IP = os.environ.get('FIRE_TV_IP', '192.168.1.50')
PORT = int(os.environ.get('FIRE_TV_PORT', '5555'))
KEY = os.path.expanduser('~/.android/adbkey')
APK = sys.argv[1] if len(sys.argv) > 1 else f'{ROOT}/apps/dnsshield/build/dns-shield.apk'
REMOTE = '/data/local/tmp/dns-shield.apk'
PARTS = '/data/local/tmp/dns_parts'
OUT = f'{ROOT}/logs'
CHUNK = 48 * 1024
PKG = 'com.altvos.dnsshield'

dev = None


def connect():
    last = None
    for a in range(5):
        try:
            d = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=30.0)
            if d.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=60.0):
                return d
        except Exception as e:
            last = e
            print('conn fail', a, type(e).__name__, e, flush=True)
        time.sleep(2)
    raise SystemExit(f'adb connect failed: {last}')


def ensure():
    global dev
    if dev is None:
        dev = connect()
    return dev


def drop():
    global dev
    try:
        if dev is not None:
            dev.close()
    except Exception:
        pass
    dev = None


def run(cmd, t=30.0, retries=3):
    last = None
    for a in range(retries):
        try:
            out = ensure().shell(cmd, transport_timeout_s=t, read_timeout_s=min(t, 60.0), timeout_s=t + 30.0)
            if isinstance(out, bytes):
                out = out.decode('utf-8', 'replace')
            return out
        except Exception as e:
            last = e
            print(f'  run error ({a + 1}/{retries}): {type(e).__name__}: {e}', flush=True)
            drop()
            time.sleep(1.5)
    raise RuntimeError(f'failed: {cmd[:70]}: {last}')


def shot(name):
    run('screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png')
    p = os.path.join(OUT, name)
    ensure().pull('/data/local/tmp/shot.png', p)
    print('pulled', p, os.path.getsize(p), flush=True)


def main():
    data = open(APK, 'rb').read()
    want_md5 = hashlib.md5(data).hexdigest()
    print('local', APK, len(data), 'md5', want_md5, flush=True)

    run('input keyevent KEYCODE_WAKEUP')
    run(f'rm -rf {PARTS} {REMOTE} {REMOTE}.b64; mkdir -p {PARTS} && echo ok')
    n = (len(data) + CHUNK - 1) // CHUNK
    for i in range(n):
        part = base64.b64encode(data[i * CHUNK:(i + 1) * CHUNK]).decode()
        want_len = len(part) + 1
        ok = False
        for attempt in range(8):
            try:
                out = run(f"echo '{part}' > {PARTS}/p{i:03d} && wc -c < {PARTS}/p{i:03d}")
                if str(want_len) in out:
                    ok = True
                    break
            except Exception as e:
                print('  part err', i, e, flush=True)
                time.sleep(2)
        if not ok:
            raise SystemExit(f'part {i} failed')
    out = run(f'cd {PARTS} && cat p* > {REMOTE}.b64 && base64 -d {REMOTE}.b64 > {REMOTE} && md5sum {REMOTE} && wc -c < {REMOTE}', t=120.0)
    print(out.strip(), flush=True)
    run(f'rm -rf {PARTS} {REMOTE}.b64')
    if want_md5 not in out:
        raise SystemExit('remote md5 mismatch')

    print('== install', flush=True)
    print(run(f'pm install -r {REMOTE}', t=180.0).strip(), flush=True)
    run(f'rm -f {REMOTE}')
    print(run(f'dumpsys package {PKG} | grep -E "versionCode|versionName|codePath|firstInstallTime"').strip(), flush=True)

    print('== launch', flush=True)
    print(run(f'am start -W -n {PKG}/.MainActivity').strip(), flush=True)
    time.sleep(3.0)
    shot('dns_shield_home.png')
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    drop()


if __name__ == '__main__':
    main()
