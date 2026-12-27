"""Read-only pre-root gate: push ghostlock_root, run --check-profile, snapshot HOME candidates and current OTA/home state."""
import base64
import hashlib
import os
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

ROOT = os.environ.get('FIRE_TV_ROOT') or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IP = os.environ.get('FIRE_TV_IP', '192.168.1.50')
PORT = int(os.environ.get('FIRE_TV_PORT', '5555'))
KEY = os.path.expanduser('~/.android/adbkey')
BIN = os.environ.get('GHOSTLOCK_BIN', f'{ROOT}/refs/ghostlock44/build/ghostlock_root')
REMOTE = '/data/local/tmp/gl_check/ghostlock_root'
PARTS = '/data/local/tmp/gl_check/parts'
CHUNK = 48 * 1024

dev = None


def connect():
    last = None
    for a in range(5):
        try:
            d = AdbDeviceTcp(IP, PORT, default_transport_timeout_s=15.0)
            if d.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=20.0):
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


def run(cmd, t=30.0, retries=2):
    global dev
    err = None
    for a in range(retries):
        try:
            out = ensure().shell(cmd, transport_timeout_s=t, read_timeout_s=t, timeout_s=t + 20.0)
            if isinstance(out, bytes):
                out = out.decode('utf-8', 'replace')
            return out
        except Exception as e:
            err = e
            print(f'  run error ({a + 1}/{retries}): {type(e).__name__}: {e}', flush=True)
            try:
                dev.close()
            except Exception:
                pass
            dev = None
            time.sleep(1.5)
    raise RuntimeError(f'command failed: {cmd[:80]}...: {err}')


def main():
    data = open(BIN, 'rb').read()
    want_md5 = hashlib.md5(data).hexdigest()
    print('local bin', len(data), 'md5', want_md5, flush=True)
    run(f'rm -rf /data/local/tmp/gl_check; mkdir -p {PARTS}')
    n = (len(data) + CHUNK - 1) // CHUNK
    for i in range(n):
        part = base64.b64encode(data[i * CHUNK:(i + 1) * CHUNK]).decode()
        want_len = len(part) + 1
        name = f'{PARTS}/p{i:03d}'
        for attempt in range(8):
            try:
                out = run(f"echo '{part}' > {name} && wc -c < {name}", t=60.0, retries=1)
                if str(want_len) in out:
                    break
            except Exception as e:
                print(f'  part {i}: attempt {attempt + 1}: {e}', flush=True)
                time.sleep(2)
        else:
            raise SystemExit(f'part {i} failed')
    out = run(f'cd {PARTS} && cat p* > ../bin.b64 && base64 -d ../bin.b64 > {REMOTE} && md5sum {REMOTE} && chmod 755 {REMOTE} && rm -rf {PARTS} ../bin.b64', t=120.0)
    print(out.strip(), flush=True)
    if want_md5 not in out:
        raise SystemExit('remote md5 mismatch')

    print('== identity', flush=True)
    for p in ('ro.product.device', 'ro.product.model', 'ro.build.display.id', 'ro.build.version.incremental',
              'ro.build.fingerprint', 'ro.boot.hardware', 'ro.boot.verifiedbootstate', 'ro.boot.veritymode',
              'ro.kernel.version' if False else 'ro.build.version.security_patch', 'sys.boot_completed'):
        print(f'{p}={run("getprop " + p).strip()}', flush=True)

    print('== device tools', flush=True)
    print(run("ls /system/bin /system/xbin 2>/dev/null | sort -u | grep -E '^(tar|gzip|gunzip|toybox|nc|base64|md5sum|find|sh)$' | tr '\\n' ' '").strip(), flush=True)
    print('tar probe:', run('tar --help 2>&1 | head -2').strip(), flush=True)
    print('toolbox:', run('getprop ro.toolbox; ls -l /system/bin/toybox 2>&1').strip(), flush=True)

    print('== check-profile (read-only)', flush=True)
    out = run(f'{REMOTE} --check-profile 2>&1; echo CHECK_RC=$?', t=60.0)
    print(out.strip(), flush=True)

    print('== HOME candidates', flush=True)
    print(run('cmd package query-activities -a android.intent.action.MAIN -c android.intent.category.HOME 2>&1 | grep -E "packageName|name=|priority|enabled" | head -40').strip(), flush=True)
    print('== launcher HOME entries', flush=True)
    print(run('dumpsys package com.amazon.tv.launcher | grep -B2 -A6 "android.intent.category.HOME" | head -80').strip(), flush=True)
    print('== altvos entry', flush=True)
    print(run('dumpsys package com.altvos | grep -E "LauncherActivity|versionCode|versionName|lastUpdateTime|firstInstallTime" | head -12').strip(), flush=True)
    print('== current home', flush=True)
    print(run('cmd package resolve-activity -a android.intent.action.MAIN -c android.intent.category.HOME 2>&1 | head -12').strip(), flush=True)
    print(run('settings get secure user_setup_complete; settings get global device_provisioned; settings get secure accessibility_enabled; settings get secure enabled_accessibility_services').strip(), flush=True)
    print('== disabled packages count', flush=True)
    print(run("pm list packages -d | wc -l; pm list packages -d | grep -E 'ota|launcher|firehomestarter|altvos|youtube'").strip(), flush=True)
    print('== OTA package states', flush=True)
    for p in ('com.amazon.device.software.ota', 'com.amazon.device.software.ota.override', 'com.amazon.firehomestarter'):
        print(run(f'dumpsys package {p} | grep -E "versionName|enabled=|stopped=" | head -4').strip(), flush=True)
    print('== ready', flush=True)


if __name__ == '__main__':
    main()
