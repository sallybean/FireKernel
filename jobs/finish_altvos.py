"""Resume altvOS install: assemble already-pushed parts in background, verify md5, install in background, launch, probe."""
import hashlib
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

APK = base.APK
OUT = base.OUT
run = base.run


def poll_file(path, timeout=180.0, label='poll'):
    t0 = time.time()
    while time.time() - t0 < timeout:
        out = run(f'if [ -f {path} ]; then echo YES; fi').strip()
        if 'YES' in out:
            return True
        time.sleep(1.0)
    print(f'{label}: timed out after {timeout}s', flush=True)
    return False


def remote_md5():
    out = run('md5sum /data/local/tmp/altvos.apk 2>/dev/null || true').strip()
    return out.split()[0] if out else ''


def main():
    data = open(APK, 'rb').read()
    want = hashlib.md5(data).hexdigest()
    print('local', APK, len(data), 'md5', want, flush=True)

    run('input keyevent KEYCODE_WAKEUP')

    have = remote_md5()
    print('remote apk md5 before:', have or '(none)', flush=True)

    if have != want:
        parts = run('ls /data/local/tmp/altvos_parts 2>/dev/null | wc -l').strip()
        print('parts on device:', parts, flush=True)
        if int(parts or '0') < 1:
            raise SystemExit('no parts on device; rerun install_altvos.py')
        # clear any stale/partial assembly state, then assemble detached
        run('rm -f /data/local/tmp/altvos.assemble.done /data/local/tmp/altvos.assemble.rc '
            '/data/local/tmp/altvos.md5 /data/local/tmp/altvos.apk /data/local/tmp/altvos.apk.b64')
        cmd = (
            "nohup sh -c 'cd /data/local/tmp/altvos_parts && cat p* > /data/local/tmp/altvos.apk.b64 && "
            "base64 -d /data/local/tmp/altvos.apk.b64 > /data/local/tmp/altvos.apk && "
            "md5sum /data/local/tmp/altvos.apk > /data/local/tmp/altvos.md5; "
            "echo $? > /data/local/tmp/altvos.assemble.rc; echo done > /data/local/tmp/altvos.assemble.done' "
            "> /dev/null 2>&1 < /dev/null & echo started"
        )
        print('assemble:', run(cmd).strip(), flush=True)
        if not poll_file('/data/local/tmp/altvos.assemble.done', timeout=240.0, label='assemble'):
            raise SystemExit('assemble did not finish')
        print('assemble rc:', run('cat /data/local/tmp/altvos.assemble.rc; cat /data/local/tmp/altvos.md5').strip(), flush=True)
        run('rm -f /data/local/tmp/altvos.apk.b64')
        have = remote_md5()
        print('remote apk md5 after:', have, flush=True)

    if have != want:
        raise SystemExit('remote md5 mismatch; aborting before install')

    run('rm -rf /data/local/tmp/altvos_parts /data/local/tmp/altvos.md5 /data/local/tmp/altvos.assemble.done /data/local/tmp/altvos.assemble.rc')
    print('== free space /data', flush=True)
    print(run('df -k /data | tail -2').strip(), flush=True)

    print('== install -r (detached)', flush=True)
    run('rm -f /data/local/tmp/altvos_install.done /data/local/tmp/altvos_install.rc /data/local/tmp/altvos_install.out')
    cmd = (
        "nohup sh -c 'pm install -r /data/local/tmp/altvos.apk > /data/local/tmp/altvos_install.out 2>&1; "
        "echo $? > /data/local/tmp/altvos_install.rc; echo done > /data/local/tmp/altvos_install.done' "
        "> /dev/null 2>&1 < /dev/null & echo started"
    )
    print(run(cmd).strip(), flush=True)
    if not poll_file('/data/local/tmp/altvos_install.done', timeout=420.0, label='install'):
        raise SystemExit('pm install did not finish')
    print('install rc:', run('cat /data/local/tmp/altvos_install.rc').strip(), flush=True)
    print('install out:', run('cat /data/local/tmp/altvos_install.out').strip(), flush=True)
    run('rm -f /data/local/tmp/altvos_install.done /data/local/tmp/altvos_install.rc /data/local/tmp/altvos_install.out /data/local/tmp/altvos.apk')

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
    base.shot('altvos_launcher.png')

    print('== second probe after 10s (stability)', flush=True)
    time.sleep(10.0)
    print('focus:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    print('proc:', run('ps | grep -E "com.altvos" | grep -v grep').strip(), flush=True)
    log = run("logcat -d -v time -t 200 | grep -iE 'altvos|AndroidRuntime|FATAL|DEBUG.*signal|libc.*Fatal|slint' | tail -40")
    print('logcat tail:\n' + log.strip(), flush=True)
    print('crashes:', run('ls -la /data/tombstones/ 2>/dev/null | tail -5').strip(), flush=True)
    base.shot('altvos_launcher_10s.png')

    print('== HOME key test (expect gathin redirect to take over)', flush=True)
    run('input keyevent KEYCODE_HOME')
    time.sleep(2.5)
    print('focus after HOME:', run('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)
    print('a11y setting:', repr(run('settings get secure enabled_accessibility_services').strip()), flush=True)
    base.shot('altvos_after_home.png')
    base.drop()


if __name__ == '__main__':
    main()
