"""Push/install the gathin launcher build whose HomeRedirectService opens altvOS, then verify HOME routing."""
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
A11Y = 'com.gathin.tvhome/com.gathin.tvhome.HomeRedirectService'


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def focus():
    return rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -2', 60.0).strip()


def state(label):
    print(f'== {label}', flush=True)
    print('focus:', focus(), flush=True)
    print('a11y setting:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
    print(rlong('dumpsys accessibility | grep -m1 -A3 "services:"', 30.0).strip(), flush=True)
    print('gathin proc:', rlong('ps | grep -E "com.gathin.tvhome|com.altvos" | grep -v grep', 30.0).strip(), flush=True)


def logs(tag):
    out = rlong(f"logcat -d -v time | grep -iE 'HomeRedirect|gathin|altvos|ActivityManager.*(START|Displayed)|FATAL' | tail -30", 60.0)
    print(f'-- logcat ({tag}):\n{out.strip()}', flush=True)


def main():
    data = open(APK, 'rb').read()
    want_md5 = hashlib.md5(data).hexdigest()
    print('local', APK, len(data), 'md5', want_md5, flush=True)

    base.run('input keyevent KEYCODE_WAKEUP')
    state('pre-install')

    print('== altvOS prefs', flush=True)
    print(rlong('run-as com.altvos ls -la /data/data/com.altvos/shared_prefs 2>&1; run-as com.altvos sh -c "cat /data/data/com.altvos/shared_prefs/*.xml" 2>&1', 60.0).strip(), flush=True)

    print('== cleanup old temp', flush=True)
    base.run(f'rm -rf {PARTS} {REMOTE} {REMOTE}.b64; mkdir -p {PARTS} && echo ready', retries=3)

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
                print(f'  part {i}: length mismatch got {out.strip()!r} want {want_len}', flush=True)
            except Exception as e:
                print(f'  part {i}: attempt {attempt + 1} failed: {e}', flush=True)
                time.sleep(2)
        if not ok:
            raise SystemExit(f'part {i} failed permanently')
        if i % 20 == 0 or i == n - 1:
            print(f'  part {i + 1}/{n}', flush=True)

    print('== assemble', flush=True)
    out = rlong(f'cd {PARTS} && cat p* > {REMOTE}.b64 && base64 -d {REMOTE}.b64 > {REMOTE} && md5sum {REMOTE} && wc -c < {REMOTE}', 120.0)
    print(out.strip(), flush=True)
    rlong(f'rm -rf {PARTS} {REMOTE}.b64', 60.0)
    if want_md5 not in out:
        raise SystemExit('remote md5 mismatch; aborting before install')

    print('== install -r', flush=True)
    print(rlong(f'pm install -r {REMOTE}', 300.0).strip(), flush=True)
    rlong(f'rm -f {REMOTE}', 30.0)

    print('== package state', flush=True)
    print(rlong('dumpsys package com.gathin.tvhome | grep -E "versionCode|versionName|lastUpdateTime|codePath|primaryCpuAbi"', 30.0).strip(), flush=True)
    p = rlong('pm path com.gathin.tvhome', 30.0).strip().replace('package:', '')
    if p:
        print('installed md5:', rlong(f'md5sum {p}', 60.0).strip(), flush=True)

    print('== re-arm a11y + grant', flush=True)
    rlong('pm grant com.gathin.tvhome android.permission.WRITE_SECURE_SETTINGS', 30.0)
    cur = rlong('settings get secure enabled_accessibility_services', 30.0).strip()
    if A11Y not in cur:
        new = (cur + ':' + A11Y).lstrip(':') if cur and cur != 'null' else A11Y
        print('a11y put:', repr(new), flush=True)
        rlong(f"settings put secure enabled_accessibility_services '{new}'", 30.0)
    rlong('settings put secure accessibility_enabled 1', 30.0)
    time.sleep(2.5)
    state('post-install')

    print('== test 1: Amazon home comes to front (am start)', flush=True)
    rlong('logcat -c', 20.0)
    print(rlong('am start -W -n com.amazon.tv.launcher/.ui.HomeActivity_vNext', 60.0).strip(), flush=True)
    for wait in (0.5, 1.0, 1.5, 2.5):
        time.sleep(wait)
        print('focus +:', focus(), flush=True)
    base.shot('home_altvos_test1.png')
    logs('test1')

    print('== test 2: HOME key from altvOS', flush=True)
    rlong('logcat -c', 20.0)
    rlong('input keyevent KEYCODE_HOME', 20.0)
    for wait in (0.4, 1.0, 1.6, 2.5):
        time.sleep(wait)
        print('focus +:', focus(), flush=True)
    base.shot('home_altvos_test2.png')
    logs('test2')

    print('== test 3: HOME from Fire TV Settings (flash into settings should be left alone)', flush=True)
    rlong('logcat -c', 20.0)
    print(rlong('am start -W -a android.settings.SETTINGS', 60.0).strip(), flush=True)
    time.sleep(2.0)
    print('focus settings:', focus(), flush=True)
    rlong('input keyevent KEYCODE_HOME', 20.0)
    time.sleep(1.2)
    print('focus right after HOME from settings:', focus(), flush=True)
    base.shot('home_altvos_test3a.png')
    logs('test3a')
    time.sleep(2.5)
    print('== test 4: HOME again from Amazon home (>2s after settings)', flush=True)
    rlong('logcat -c', 20.0)
    rlong('input keyevent KEYCODE_HOME', 20.0)
    time.sleep(3.0)
    print('focus:', focus(), flush=True)
    base.shot('home_altvos_test4.png')
    logs('test4')

    state('final')
    print('crash:', rlong('logcat -b crash -d -v time | tail -10', 60.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
