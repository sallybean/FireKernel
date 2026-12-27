"""Push the API-25-patched altvOS debug APK in atomic base64 parts, install, launch, and probe runtime."""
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
APK = sys.argv[1] if len(sys.argv) > 1 else f'{ROOT}/refs/altvOS/app/build/outputs/apk/debug/altvOS-armeabi-v7a-0.5.0-debug.apk'
REMOTE = '/data/local/tmp/altvos.apk'
PARTS = '/data/local/tmp/altvos_parts'
OUT = f'{ROOT}/logs'
CHUNK = 48 * 1024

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


def raw(cmd, t=30.0):
    return ensure().shell(cmd, transport_timeout_s=t, read_timeout_s=min(t, 60.0), timeout_s=t + 30.0)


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
    run(f'rm -rf {PARTS} {REMOTE} {REMOTE}.b64 /data/local/tmp/altvos-0.5.0.apk; mkdir -p {PARTS} && echo ready', retries=3)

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

    print('== free space /data', flush=True)
    print(run('df -k /data | tail -2').strip(), flush=True)

    print('== install -r', flush=True)
    print(run(f'pm install -r {REMOTE}', t=300.0, retries=2).strip(), flush=True)
    run(f'rm -f {REMOTE}')

    print('== package state', flush=True)
    print(run('dumpsys package com.altvos | grep -E "versionCode|versionName|lastUpdateTime|firstInstallTime|codePath|primaryCpuAbi|nativeLibraryDir"').strip(), flush=True)
    print('native libs:', run('ls -la /data/app/com.altvos-*/lib/arm/ 2>/dev/null || find /data/app -maxdepth 3 -name "libaltvos.so" 2>/dev/null').strip(), flush=True)

    print('== start launcher', flush=True)
    run('logcat -c')
    print(run('am start -W -n com.altvos/.LauncherActivity').strip(), flush=True)
    time.sleep(8.0)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    print('proc:', run('ps | grep -E "com.altvos" | grep -v grep').strip(), flush=True)
    log = run("logcat -d -v time -t 800 | grep -iE 'altvos|altvOS|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|ActivityManager.*altvos|slint|RustStdoutStderr' | tail -80")
    print('logcat:\n' + log.strip(), flush=True)
    shot('altvos_050_launcher.png')

    print('== second probe after 10s (stability)', flush=True)
    time.sleep(10.0)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    print('proc:', run('ps | grep -E "com.altvos" | grep -v grep').strip(), flush=True)
    log = run("logcat -d -v time -t 200 | grep -iE 'altvos|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|slint' | tail -40")
    print('logcat tail:\n' + log.strip(), flush=True)
    print('crashes:', run('ls -la /data/tombstones/ 2>/dev/null | tail -5').strip(), flush=True)
    shot('altvos_050_10s.png')

    print('== HOME key test (expect gathin redirect to take over)', flush=True)
    run('input keyevent KEYCODE_HOME')
    time.sleep(2.5)
    print('focus after HOME:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    print('a11y setting:', repr(run('settings get secure enabled_accessibility_services').strip()), flush=True)
    shot('altvos_050_after_home.png')
    drop()


if __name__ == '__main__':
    main()
