"""Install the gathin build that filters KEYCODE_HOME in onKeyEvent, arm it, and probe HOME routing timing."""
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
LOGPAT = "HomeRedirect|gathin|altvos|ActivityManager.*(START|Displayed|stopped)|FireTVKeyPolicyManager|FATAL|KeyEventDispatcher"


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def focus():
    return rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -2', 60.0).strip()


def a11y_dump(tag):
    print(f'-- a11y dump ({tag})', flush=True)
    out = rlong("dumpsys accessibility | grep -n -A60 'HomeRedirectService' | head -70", 60.0)
    print(out.strip(), flush=True)


def logs(tag, lines=60):
    out = rlong(f"logcat -d -v time | grep -E '{LOGPAT}' | tail -{lines}", 60.0)
    print(f'-- logcat ({tag}):\n{out.strip()}', flush=True)


def state(label):
    print(f'== {label}', flush=True)
    print('focus:', focus(), flush=True)
    print('a11y setting:', repr(rlong('settings get secure enabled_accessibility_services', 30.0).strip()), flush=True)
    print('gathin proc:', rlong('ps | grep -E "com.gathin.tvhome|com.altvos" | grep -v grep', 30.0).strip(), flush=True)


def home_probe(label, settle0=0.35, settle1=0.6, settle2=1.2, settle3=3.0):
    print(f'== HOME probe: {label}', flush=True)
    rlong('logcat -c', 20.0)
    t0 = time.time()
    rlong('input keyevent KEYCODE_HOME', 20.0)
    t1 = time.time()
    print(f'input keyevent returned after {t1 - t0:.2f}s', flush=True)
    for wait in (settle0, settle1, settle2, settle3):
        time.sleep(wait)
        print(f'focus +{time.time() - t0:.2f}s:', focus().splitlines()[0] if focus() else '?', flush=True)
    logs(label)
    base.shot(f'filter_{label}.png')


def main():
    data = open(APK, 'rb').read()
    want_md5 = hashlib.md5(data).hexdigest()
    print('local', APK, len(data), 'md5', want_md5, flush=True)

    base.run('input keyevent KEYCODE_WAKEUP')
    state('pre-install')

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

    print('== arm a11y + grant', flush=True)
    rlong('pm grant com.gathin.tvhome android.permission.WRITE_SECURE_SETTINGS', 30.0)
    rlong(f"settings put secure enabled_accessibility_services '{A11Y}'", 30.0)
    rlong('settings put secure accessibility_enabled 1', 30.0)
    time.sleep(2.0)
    state('after-arm-1')
    a11y_dump('after-arm-1')

    # Toggle off/on to force the system to re-read the service XML and bind the new flags.
    print('== toggle a11y service off/on', flush=True)
    rlong("settings put secure enabled_accessibility_services ''", 30.0)
    rlong('settings put secure accessibility_enabled 0', 30.0)
    time.sleep(1.5)
    rlong(f"settings put secure enabled_accessibility_services '{A11Y}'", 30.0)
    rlong('settings put secure accessibility_enabled 1', 30.0)
    time.sleep(2.5)
    state('after-toggle')
    a11y_dump('after-toggle')

    print('== ensure altvOS is in front before probing', flush=True)
    rlong('am start -n com.altvos/.LauncherActivity', 60.0)
    time.sleep(2.0)
    print('focus:', focus(), flush=True)

    home_probe('probe1_from_altvos')
    if rlong('logcat -d -v time | grep -c "home key via a11y filter"', 30.0).strip() == '0':
        print('== filter did not see HOME; stopping after probe1', flush=True)
        state('final')
        print('crash:', rlong('logcat -b crash -d -v time | tail -10', 60.0).strip(), flush=True)
        base.drop()
        return

    home_probe('probe2_from_altvos_again')

    print('== non-HOME key check (DPAD_RIGHT should not touch HomeRedirect)', flush=True)
    rlong('logcat -c', 20.0)
    rlong('input keyevent KEYCODE_DPAD_RIGHT', 20.0)
    time.sleep(1.0)
    print('DPAD_RIGHT logcat lines:', len(rlong("logcat -d -v time | grep -E 'HomeRedirect|home key via a11y'", 30.0).strip().splitlines()), flush=True)
    print('focus:', focus(), flush=True)
    base.shot('filter_after_dpad_right.png')

    print('== test HOME from Amazon home (am start Amazon home first)', flush=True)
    rlong('am start -n com.amazon.tv.launcher/.ui.HomeActivity_vNext', 60.0)
    time.sleep(2.5)
    print('focus (expect amazon or altvos):', focus(), flush=True)
    home_probe('probe3_from_amazon_home')

    state('final')
    print('crash:', rlong('logcat -b crash -d -v time | tail -10', 60.0).strip(), flush=True)
    print('dumpsys input filter:', rlong('dumpsys input | grep -iE "filter" | head -20', 60.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
