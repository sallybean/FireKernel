"""Snapshot device state: launcher packages, focus, disabled count, altvOS updater traces."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base


def rlong(cmd, secs=60.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    base.run('input keyevent KEYCODE_WAKEUP')
    print('== id', flush=True)
    print(rlong('id', 15.0).strip(), flush=True)
    print('== uptime', flush=True)
    print(rlong('cat /proc/uptime', 15.0).strip(), flush=True)
    print('== altvos package', flush=True)
    print(rlong('dumpsys package com.altvos | grep -E "versionCode|versionName|minSdk|targetSdk|codePath|lastUpdateTime|firstInstallTime|primaryCpuAbi|flags" | head -20', 30.0).strip(), flush=True)
    print('== altvos base.apk', flush=True)
    print(rlong('ls -la /data/app/com.altvos*/base.apk 2>/dev/null; md5sum /data/app/com.altvos*/base.apk 2>/dev/null; ls -la /data/app/ | grep -i -E "altvos|gathin"', 30.0).strip(), flush=True)
    print('== gathin package', flush=True)
    print(rlong('dumpsys package com.gathin.tvhome | grep -E "versionCode|versionName|codePath|lastUpdateTime" | head -10', 30.0).strip(), flush=True)
    print('== disabled', flush=True)
    d = rlong('pm list packages -d', 30.0).strip()
    print(d, flush=True)
    print('disabled_count=', len([x for x in d.splitlines() if x.startswith('package:')]), flush=True)
    print('== thirdparty', flush=True)
    print(rlong('pm list packages -3', 30.0).strip(), flush=True)
    print('== home resolve', flush=True)
    print(rlong('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME', 30.0).strip(), flush=True)
    print('== focus', flush=True)
    print(rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -2', 60.0).strip(), flush=True)
    print('== a11y', flush=True)
    print(rlong('settings get secure enabled_accessibility_services; settings get secure accessibility_enabled', 20.0).strip(), flush=True)
    print('== recent altvos files', flush=True)
    print(rlong('ls -lat /data/data/com.altvos/ 2>/dev/null | head -20; ls -la /sdcard/Download /sdcard/ 2>/dev/null | head -40', 30.0).strip(), flush=True)
    print('== altvos prefs', flush=True)
    print(rlong('run-as com.altvos ls -la shared_prefs 2>&1 | head -10; run-as com.altvos cat shared_prefs/LauncherActivity.xml 2>&1 | head -40', 30.0).strip(), flush=True)
    print('== altvos logcat', flush=True)
    print(rlong("logcat -d -v time -t 400 | grep -iE 'altvos|updater|DownloadManager|packageinstaller|PackageManager.*altvos' | tail -50", 40.0).strip(), flush=True)
    try:
        base.shot('check_now.png')
    except Exception as e:
        print('shot failed', type(e).__name__, e, flush=True)
    base.drop()


if __name__ == '__main__':
    main()
