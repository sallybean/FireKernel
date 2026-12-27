"""Push a freshly built altvOS APK in base64 parts, assemble, install -r, launch, and probe runtime.

Usage: python install_altvos_v2.py [apk-path]
Long operations (assemble, pm install) use a per-call transport_timeout_s so the
adb-shell 15s select timeout does not cut them off.
"""
import base64
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

APK = sys.argv[1] if len(sys.argv) > 1 else base.APK
REMOTE = '/data/local/tmp/altvos.apk'
PARTS = '/data/local/tmp/altvos_parts'
CHUNK = 48 * 1024


def rlong(cmd, secs=600.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def try_long(cmd, secs=600.0, attempts=2, label='cmd'):
    last = None
    for a in range(attempts):
        try:
            return rlong(cmd, secs)
        except Exception as e:
            last = e
            print(f'  {label} attempt {a + 1}/{attempts} failed: {type(e).__name__}: {e}', flush=True)
            base.drop()
            time.sleep(2.0)
    raise SystemExit(f'{label} failed after {attempts} attempts: {last}')


def main():
    data = open(APK, 'rb').read()
    want = hashlib.md5(data).hexdigest()
    print('local', APK, len(data), 'md5', want, flush=True)

    base.run('input keyevent KEYCODE_WAKEUP')
    base.run(f'rm -rf {PARTS} {REMOTE} {REMOTE}.b64; mkdir -p {PARTS} && echo ready', retries=3)
    n = (len(data) + CHUNK - 1) // CHUNK
    print(f'== pushing {n} parts ({len(data)} bytes)', flush=True)
    t0 = time.time()
    for i in range(n):
        part = base64.b64encode(data[i * CHUNK:(i + 1) * CHUNK]).decode()
        want_len = len(part) + 1
        name = f'{PARTS}/p{i:03d}'
        ok = False
        for attempt in range(8):
            try:
                out = base.run(f"echo '{part}' > {name} && wc -c < {name}", t=60.0, retries=1)
                if str(want_len) in out:
                    ok = True
                    break
                print(f'  part {i}: length mismatch got {out.strip()!r} want {want_len}', flush=True)
            except Exception as e:
                print(f'  part {i}: attempt {attempt + 1} failed: {e}', flush=True)
                time.sleep(2)
        if not ok:
            raise SystemExit(f'part {i} failed permanently')
        if i % 25 == 0 or i == n - 1:
            print(f'  part {i + 1}/{n}  ({time.time() - t0:.0f}s)', flush=True)

    print('== assemble (long transport timeout)', flush=True)
    t0 = time.time()
    out = try_long(
        f'cd {PARTS} && cat p* > {REMOTE}.b64 && base64 -d {REMOTE}.b64 > {REMOTE} && '
        f'md5sum {REMOTE} && wc -c < {REMOTE}', secs=900.0, attempts=2, label='assemble')
    print(f'assemble took {time.time() - t0:.1f}s:', out.strip(), flush=True)
    if want not in out:
        raise SystemExit(f'remote md5 mismatch after assemble: {out.strip()!r}')
    rlong(f'rm -rf {PARTS} {REMOTE}.b64', 60.0)

    print('== pm install -r (long transport timeout)', flush=True)
    t0 = time.time()
    out = try_long(f'pm install -r {REMOTE}', secs=600.0, attempts=2, label='pm install')
    print(f'pm install took {time.time() - t0:.1f}s:', out.strip(), flush=True)
    if 'Success' not in out:
        raise SystemExit(f'pm install did not report Success: {out.strip()!r}')
    rlong(f'rm -f {REMOTE}', 30.0)

    print('== package state', flush=True)
    print(rlong('dumpsys package com.altvos | grep -E "versionCode|versionName|lastUpdateTime|firstInstallTime|codePath|primaryCpuAbi|nativeLibraryDir"', 60.0).strip(), flush=True)
    print('installed apk md5:', rlong('md5sum /data/app/com.altvos-*/base.apk 2>/dev/null || md5sum $(pm path com.altvos | cut -d: -f2)', 60.0).strip(), flush=True)
    print('expected apk md5:  ', want, flush=True)

    print('== start launcher', flush=True)
    rlong('logcat -c; logcat -b crash -c', 30.0)
    rlong('am force-stop com.altvos', 30.0)
    print(rlong('am start -W -n com.altvos/.LauncherActivity', 120.0).strip(), flush=True)
    time.sleep(8.0)
    print('focus:', rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4', 60.0).strip(), flush=True)
    print('proc:', rlong('ps | grep -E "com.altvos" | grep -v grep', 30.0).strip(), flush=True)
    print('== crash buffer', flush=True)
    print(rlong('logcat -b crash -d -v time | tail -60', 60.0).strip(), flush=True)
    log = rlong("logcat -d -v time -t 800 | grep -iE 'altvos|altvOS|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|ActivityManager.*altvos|slint|RustStdoutStderr|UnsatisfiedLinkError' | tail -60", 90.0)
    print('logcat:\n' + log.strip(), flush=True)
    base.shot('altvos_launcher.png')

    print('== stability probe +10s', flush=True)
    time.sleep(10.0)
    print('focus:', rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4', 60.0).strip(), flush=True)
    print('proc:', rlong('ps | grep -E "com.altvos" | grep -v grep', 30.0).strip(), flush=True)
    log = rlong("logcat -d -v time -t 200 | grep -iE 'altvos|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|slint' | tail -30", 60.0)
    print('logcat tail:\n' + log.strip(), flush=True)
    print('tombstones:', rlong('ls -la /data/tombstones/ 2>/dev/null | tail -5', 30.0).strip(), flush=True)
    base.shot('altvos_launcher_10s.png')

    print('== HOME key test', flush=True)
    rlong('input keyevent KEYCODE_HOME', 30.0)
    time.sleep(2.5)
    print('focus after HOME:', rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4', 60.0).strip(), flush=True)
    print('a11y setting:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
    base.shot('altvos_after_home.png')
    base.drop()


if __name__ == '__main__':
    main()
