"""Finish altvOS 0.4.4 install: assemble already-pushed parts, verify, install, launch, screenshot."""
import hashlib
import os
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.sign_cryptography import CryptographySigner

IP = '192.168.1.50'
KEY = os.path.expanduser('~/.android/adbkey')
APK = '/path/to/firetv/refs/altvOS/app/build/outputs/apk/debug/altvOS-armeabi-v7a-0.4.4-debug.apk'
REMOTE = '/data/local/tmp/altvos.apk'
PARTS = '/data/local/tmp/altvos_parts'
OUT = '/path/to/firetv/logs'

dev = None


def connect():
    last = None
    for a in range(5):
        try:
            d = AdbDeviceTcp(IP, 5555, default_transport_timeout_s=120.0)
            if d.connect(rsa_keys=[CryptographySigner(KEY)], auth_timeout_s=20.0, read_timeout_s=120.0):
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


def raw(cmd, t=120.0):
    return ensure().shell(cmd, transport_timeout_s=t, read_timeout_s=t, timeout_s=t + 30.0)


def run(cmd, t=120.0, retries=2):
    err = None
    for a in range(retries):
        try:
            out = raw(cmd, t)
            if isinstance(out, bytes):
                out = out.decode('utf-8', 'replace')
            return out
        except Exception as e:
            err = e
            print(f'  run error ({a + 1}/{retries}): {type(e).__name__}: {e}', flush=True)
            drop()
            time.sleep(1.5)
    raise RuntimeError(f'command failed: {cmd[:80]}...: {err}')


def shot(name):
    try:
        run('screencap -p /data/local/tmp/shot.png && chmod 666 /data/local/tmp/shot.png', 60.0)
        p = os.path.join(OUT, name)
        ensure().pull('/data/local/tmp/shot.png', p)
        print('pulled', name, os.path.getsize(p), flush=True)
    except Exception as e:
        print('shot failed', name, type(e).__name__, e, flush=True)


def main():
    data = open(APK, 'rb').read()
    want_md5 = hashlib.md5(data).hexdigest()
    print('local', len(data), 'md5', want_md5, flush=True)

    nparts = run(f'ls {PARTS} 2>/dev/null | wc -l').strip()
    print('parts on device:', nparts, flush=True)

    print('== assemble', flush=True)
    t0 = time.time()
    out = run(f'cd {PARTS} && cat p* > {REMOTE}.b64 && base64 -d {REMOTE}.b64 > {REMOTE} && md5sum {REMOTE} && wc -c < {REMOTE}', 400.0, retries=2)
    print(f'assemble took {time.time() - t0:.1f}s:', out.strip(), flush=True)
    run('rm -rf /data/local/tmp/altvos_parts /data/local/tmp/altvos.apk.b64')
    if want_md5 not in out:
        raise SystemExit('remote md5 mismatch; aborting before install')

    print('== install -r', flush=True)
    t0 = time.time()
    print(run(f'pm install -r {REMOTE}', 400.0, retries=2).strip(), f'({time.time() - t0:.1f}s)', flush=True)
    run(f'rm -f {REMOTE}')

    print('== package state', flush=True)
    print(run('dumpsys package com.altvos | grep -E "versionCode|versionName|lastUpdateTime|firstInstallTime|codePath|primaryCpuAbi|nativeLibraryDir"').strip(), flush=True)

    print('== start launcher', flush=True)
    run('input keyevent KEYCODE_WAKEUP')
    run('logcat -c')
    print(run('am start -W -n com.altvos/.LauncherActivity').strip(), flush=True)
    time.sleep(8.0)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    print('proc:', run('ps | grep -E "com.altvos" | grep -v grep').strip(), flush=True)
    log = run("logcat -d -v time -t 800 | grep -iE 'altvos|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|ActivityManager.*altvos|slint|RustStdoutStderr' | tail -60")
    print('logcat:\n' + log.strip(), flush=True)
    shot('altvos_044_launcher.png')

    print('== stability probe +10s', flush=True)
    time.sleep(10.0)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    print('proc:', run('ps | grep -E "com.altvos" | grep -v grep').strip(), flush=True)
    log = run("logcat -d -v time -t 300 | grep -iE 'AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|slint|RustStdoutStderr' | tail -30")
    print('logcat tail:\n' + log.strip(), flush=True)
    print('crashes:', run('ls -la /data/tombstones/ 2>/dev/null | tail -4').strip(), flush=True)
    shot('altvos_044_10s.png')
    drop()


if __name__ == '__main__':
    main()
