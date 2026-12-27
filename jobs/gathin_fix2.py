"""Install gathin release (PhotoDream API25 fix) via fast ADB push with chunked fallback, then verify dream."""
import base64
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

APK = '/path/to/firetv/fire-tv-cleanup/launcher/app/build/outputs/apk/release/app-release.apk'
REMOTE = '/data/local/tmp/tvhome.apk'
PARTS = '/data/local/tmp/tvhome_parts'
CHUNK = 48 * 1024


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    return out.decode('utf-8', 'replace') if isinstance(out, bytes) else out


def push_chunked(data):
    rlong(f'rm -rf {PARTS} {REMOTE} {REMOTE}.b64; mkdir -p {PARTS} && echo ready', 60.0)
    n = (len(data) + CHUNK - 1) // CHUNK
    print(f'== pushing {n} parts', flush=True)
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
            except Exception as e:
                print(f'  part {i}: attempt {attempt + 1} failed: {e}', flush=True)
                time.sleep(2)
        if not ok:
            raise SystemExit(f'part {i} failed permanently')
        if i % 20 == 0 or i == n - 1:
            print(f'  part {i + 1}/{n}', flush=True)
    out = rlong(f'cd {PARTS} && cat p* > {REMOTE}.b64 && base64 -d {REMOTE}.b64 > {REMOTE} && md5sum {REMOTE}', 180.0)
    print(out.strip(), flush=True)
    rlong(f'rm -rf {PARTS} {REMOTE}.b64', 60.0)
    return out


def main():
    data = open(APK, 'rb').read()
    want_md5 = hashlib.md5(data).hexdigest()
    print('local', APK, len(data), 'md5', want_md5, flush=True)
    base.run('input keyevent KEYCODE_WAKEUP', 15.0)

    pushed = False
    try:
        print('== direct adb push', flush=True)
        d = base.ensure()
        d.push(APK, REMOTE, st_mode=0o644, transport_timeout_s=300.0, read_timeout_s=300.0, timeout_s=360.0)
        out = rlong(f'md5sum {REMOTE} && wc -c < {REMOTE}', 60.0)
        print(out.strip(), flush=True)
        pushed = want_md5 in out
        if not pushed:
            print('direct push md5 mismatch, falling back', flush=True)
    except Exception as e:
        print('direct push failed:', type(e).__name__, e, flush=True)
        base.drop()
        time.sleep(1.5)

    if not pushed:
        out = push_chunked(data)
        if want_md5 not in out:
            raise SystemExit('remote md5 mismatch after chunked push; aborting')

    print('== install -r', flush=True)
    print(rlong(f'pm install -r {REMOTE}', 300.0).strip(), flush=True)
    rlong(f'rm -f {REMOTE}', 30.0)

    print('== package state', flush=True)
    print(rlong('dumpsys package com.gathin.tvhome | grep -E "versionCode|versionName|lastUpdateTime|codePath|primaryCpuAbi"', 30.0).strip(), flush=True)
    p = rlong('pm path com.gathin.tvhome', 30.0).strip().replace('package:', '')
    if p:
        got = rlong(f'md5sum {p}', 60.0).strip()
        print('installed md5:', got, flush=True)
        print('md5 match:', want_md5 in got, flush=True)
    print('a11y:', repr(rlong('settings get secure enabled_accessibility_services; settings get secure accessibility_enabled', 20.0).strip()), flush=True)

    print('== dream test: clear crash log, sleep, check, wake', flush=True)
    rlong('logcat -c -b crash; logcat -c', 20.0)
    rlong('input keyevent KEYCODE_SLEEP', 20.0)
    time.sleep(6.0)
    print('dreams after sleep:', rlong('dumpsys dreams | head -25', 40.0).strip()[:1500], flush=True)
    cr = rlong('logcat -d -b crash -v time | tail -25', 30.0).strip()
    print('crash during dream:', cr[:2500] or '(empty)', flush=True)
    print('dream log lines:', rlong("logcat -d -v time | grep -E 'DreamController|PhotoDream|gathin' | tail -15", 30.0).strip()[:2500], flush=True)
    rlong('input keyevent KEYCODE_WAKEUP', 20.0)
    time.sleep(2.0)
    print('focus after wake:', rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 40.0).strip(), flush=True)
    print('uptime:', rlong('uptime', 15.0).strip(), flush=True)
    base.shot('after_gathin_fix.png')
    base.drop()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
