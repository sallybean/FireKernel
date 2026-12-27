"""Finish altvOS install: assemble + pm install using long per-read transport timeouts, then launch/probe."""
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

APK = base.APK
OUT = base.OUT
REMOTE = '/data/local/tmp/altvos.apk'
PARTS = '/data/local/tmp/altvos_parts'
WANT_MD5 = '4a6e80c4216e016c8a1920a23986fcf3'


def rlong(cmd, secs=600.0):
    """Run a command whose next byte may be up to `secs` away (transport_timeout_s is the select timeout)."""
    dev = base.ensure()
    out = dev.shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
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
    assert want == WANT_MD5

    rlong('input keyevent KEYCODE_WAKEUP', 30.0)
    have = rlong(f'md5sum {REMOTE} 2>/dev/null || true', 30.0).strip().split(' ')[0] if True else ''
    print('remote apk md5 before:', have or '(none)', flush=True)

    if have != want:
        parts = rlong(f'ls {PARTS} 2>/dev/null | wc -l', 30.0).strip()
        print('parts on device:', parts, flush=True)
        if int(parts or '0') < 1:
            raise SystemExit('no parts on device')
        rlong(f'rm -f {REMOTE}.b64 {REMOTE}', 30.0)
        print('== assemble (long transport timeout)', flush=True)
        t0 = time.time()
        out = try_long(
            f'cd {PARTS} && cat p* > {REMOTE}.b64 && base64 -d {REMOTE}.b64 > {REMOTE} && '
            f'md5sum {REMOTE} && wc -c < {REMOTE}', secs=900.0, attempts=2, label='assemble')
        print(f'assemble took {time.time() - t0:.1f}s:', out.strip(), flush=True)
        if want not in out:
            raise SystemExit(f'remote md5 mismatch after assemble: {out.strip()!r}')

    have = rlong(f'md5sum {REMOTE} 2>/dev/null || true', 30.0).strip().split(' ')[0] if True else ''
    print('remote apk md5 after:', have, flush=True)
    if have != want:
        raise SystemExit('remote md5 mismatch; aborting before install')

    rlong(f'rm -rf {PARTS} {REMOTE}.b64', 60.0)
    print('== df /data', flush=True)
    print(rlong('df -k /data | tail -2', 30.0).strip(), flush=True)

    print('== pm install -r (long transport timeout)', flush=True)
    t0 = time.time()
    out = try_long(f'pm install -r {REMOTE}', secs=1500.0, attempts=2, label='pm install')
    print(f'pm install took {time.time() - t0:.1f}s:', out.strip(), flush=True)
    if 'Success' not in out:
        raise SystemExit(f'pm install did not report Success: {out.strip()!r}')
    rlong(f'rm -f {REMOTE}', 30.0)

    print('== package state', flush=True)
    print(rlong('dumpsys package com.altvos | grep -E "versionCode|versionName|lastUpdateTime|firstInstallTime|codePath|primaryCpuAbi|nativeLibraryDir"', 60.0).strip(), flush=True)
    print('native libs:', rlong('ls -la /data/app/com.altvos-*/lib/arm/ 2>/dev/null || find /data/app -maxdepth 3 -name "libaltvos.so" 2>/dev/null', 60.0).strip(), flush=True)

    print('== start launcher', flush=True)
    rlong('logcat -c', 30.0)
    print(rlong('am start -W -n com.altvos/.LauncherActivity', 120.0).strip(), flush=True)
    time.sleep(8.0)
    print('focus:', rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4', 60.0).strip(), flush=True)
    print('proc:', rlong('ps | grep -E "com.altvos" | grep -v grep', 30.0).strip(), flush=True)
    log = rlong("logcat -d -v time -t 800 | grep -iE 'altvos|altvOS|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|ActivityManager.*altvos|slint|RustStdoutStderr' | tail -80", 90.0)
    print('logcat:\n' + log.strip(), flush=True)
    base.shot('altvos_launcher.png')

    print('== second probe after 10s (stability)', flush=True)
    time.sleep(10.0)
    print('focus:', rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4', 60.0).strip(), flush=True)
    print('proc:', rlong('ps | grep -E "com.altvos" | grep -v grep', 30.0).strip(), flush=True)
    log = rlong("logcat -d -v time -t 200 | grep -iE 'altvos|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|slint' | tail -40", 60.0)
    print('logcat tail:\n' + log.strip(), flush=True)
    print('crashes:', rlong('ls -la /data/tombstones/ 2>/dev/null | tail -5', 30.0).strip(), flush=True)
    base.shot('altvos_launcher_10s.png')

    print('== HOME key test (expect gathin redirect to take over)', flush=True)
    rlong('input keyevent KEYCODE_HOME', 30.0)
    time.sleep(2.5)
    print('focus after HOME:', rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4', 60.0).strip(), flush=True)
    print('a11y setting:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
    base.shot('altvos_after_home.png')
    base.drop()


if __name__ == '__main__':
    main()
