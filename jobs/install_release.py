"""Push the release-signed gathin tvhome APK in atomic base64 parts, install, and test HOME redirect."""
import base64
import hashlib
import os
import sys
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')
APK = '/path/to/firetv/fire-tv-cleanup/launcher/app/build/outputs/apk/release/app-release.apk'
REMOTE = '/data/local/tmp/tvhome.apk'
PARTS = '/data/local/tmp/tvhome_parts'
OUT = '/path/to/firetv/logs'
CHUNK = 48 * 1024

dev = None


def connect():
    last = None
    for a in range(5):
        try:
            d = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=15.0)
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


def drop():
    global dev
    try:
        if dev is not None:
            dev.close()
    except Exception:
        pass
    dev = None


def raw(cmd, t=30.0):
    return ensure().shell(cmd, read_timeout_s=t, timeout_s=t + 20.0)


def run(cmd, t=30.0, retries=1):
    global dev
    err = None
    for a in range(retries):
        try:
            out = raw(cmd, t)
            if isinstance(out, bytes):
                out = out.decode('utf-8', 'replace')
            return out
        except Exception as e:
            err = e
            print(f'  run error (attempt {a + 1}/{retries}): {type(e).__name__}: {e}', flush=True)
            drop()
            time.sleep(1.5)
    raise RuntimeError(f'command failed after {retries} attempts: {cmd[:80]}...: {err}')


def shot(name):
    try:
        run('screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png')
        p = os.path.join(OUT, name)
        ensure().pull('/data/local/tmp/shot.png', p)
        print('pulled', name, os.path.getsize(p), flush=True)
    except Exception as e:
        print('shot failed', name, type(e).__name__, e, flush=True)


def main():
    data = open(APK, 'rb').read()
    want_md5 = hashlib.md5(data).hexdigest()
    print('local', APK, len(data), 'md5', want_md5, flush=True)

    run('input keyevent KEYCODE_WAKEUP')
    print('== cleanup old temp', flush=True)
    run(f'rm -rf {PARTS} {REMOTE} /data/local/tmp/tvhome.b64; mkdir -p {PARTS} && echo ready', retries=3)

    n = (len(data) + CHUNK - 1) // CHUNK
    print(f'== pushing {n} parts', flush=True)
    for i in range(n):
        part = base64.b64encode(data[i * CHUNK:(i + 1) * CHUNK]).decode()
        want_len = len(part) + 1
        name = f'{PARTS}/p{i:03d}'
        ok = False
        for attempt in range(8):
            try:
                out = run(f"echo '{part}' > {name} && wc -c < {name}", t=60.0, retries=1)
                if str(want_len) in out:
                    ok = True
                    break
                print(f'  part {i}: length mismatch got {out.strip()!r} want {want_len}', flush=True)
            except Exception as e:
                print(f'  part {i}: attempt {attempt + 1} failed: {e}', flush=True)
                time.sleep(2)
        if not ok:
            raise SystemExit(f'part {i} failed permanently')
        if i % 10 == 0 or i == n - 1:
            print(f'  part {i + 1}/{n}', flush=True)

    print('== assemble', flush=True)
    out = run(f'cd {PARTS} && cat p* > {REMOTE}.b64 && base64 -d {REMOTE}.b64 > {REMOTE} && md5sum {REMOTE} && wc -c < {REMOTE}', t=120.0, retries=3)
    print(out.strip(), flush=True)
    run(f'rm -rf {PARTS} {REMOTE}.b64')
    if want_md5 not in out:
        raise SystemExit('remote md5 mismatch; aborting before install')

    print('== install -r', flush=True)
    print(run(f'pm install -r {REMOTE}', t=240.0, retries=2).strip(), flush=True)
    run(f'rm -f {REMOTE}')

    print('== package state', flush=True)
    print(run('dumpsys package com.gathin.tvhome | grep -E "versionCode|versionName|lastUpdateTime|firstInstallTime"').strip(), flush=True)
    print('grant:', run('pm grant com.gathin.tvhome android.permission.WRITE_SECURE_SETTINGS; echo rc=$?').strip(), flush=True)
    print('a11y setting:', repr(run('settings get secure enabled_accessibility_services').strip()), flush=True)
    print('a11y enabled:', repr(run('settings get secure accessibility_enabled').strip()), flush=True)

    print('== start launcher', flush=True)
    print(run('am start -n com.gathin.tvhome/.MainActivity').strip(), flush=True)
    time.sleep(3.5)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus" | head -2').strip(), flush=True)
    print('a11y services:\n' + run('dumpsys accessibility | grep -A6 "services:" | head -12').strip(), flush=True)
    shot('release_launcher.png')

    print('== HOME key test', flush=True)
    run('logcat -c')
    run('input keyevent KEYCODE_HOME')
    time.sleep(2.5)
    print('focus after HOME:', run('dumpsys window | grep -E "mCurrentFocus" | head -2').strip(), flush=True)
    log = run("logcat -d -v time -t 400 | grep -iE 'HomeRedirect|gathin|Activity start request|ActivityTaskManager|ActivityManager.*gathin' | tail -30")
    print('logcat:\n' + log.strip(), flush=True)
    shot('release_after_home.png')

    print('== second HOME press (from launcher) to confirm steady state', flush=True)
    run('logcat -c')
    run('input keyevent KEYCODE_HOME')
    time.sleep(2.0)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus" | head -2').strip(), flush=True)
    print(run("logcat -d -v time -t 200 | grep -iE 'HomeRedirect|Activity start request' | tail -10").strip(), flush=True)
    drop()


if __name__ == '__main__':
    main()
