"""Probe why com.altvos does not stay foreground: capture crash buffer + full logcat around a manual launch."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base


def r(cmd, secs=60.0):
    dev = base.ensure()
    out = dev.shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 30.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def main():
    print('== package / stopped state', flush=True)
    print(r('dumpsys package com.altvos | grep -E "stopped=|enabled=|pkgFlags|hidden=|suspended=" | head -10').strip(), flush=True)
    print(r('cmd package resolve-activity --brief -c android.intent.category.LEANBACK_LAUNCHER com.altvos').strip(), flush=True)
    print(r('cmd package resolve-activity --brief -c android.intent.category.HOME com.altvos').strip(), flush=True)

    print('== clear logs + force-stop + launch', flush=True)
    r('logcat -c; logcat -b crash -c')
    print(r('am force-stop com.altvos; am start -W -n com.altvos/.LauncherActivity').strip(), flush=True)
    time.sleep(4.0)

    print('== crash buffer', flush=True)
    print(r('logcat -b crash -d -v time | tail -120').strip(), flush=True)

    print('== main logcat filtered', flush=True)
    log = r("logcat -d -v time | grep -iE 'altvos|AndroidRuntime|FATAL EXCEPTION|libc  |DEBUG   |tombstone|ActivityManager.*(Process|Killing|Start proc|Displayed)|ActivityTaskManager|PackageManager.*altvos|art     ' | tail -160", 120.0)
    print(log.strip(), flush=True)

    print('== procs', flush=True)
    print(r('ps | grep -i altvos | grep -v grep').strip() or '(no altvos process)', flush=True)

    print('== focus', flush=True)
    print(r('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4').strip(), flush=True)

    print('== tombstones', flush=True)
    print(r('ls -lat /data/tombstones/ 2>/dev/null | head -6').strip(), flush=True)

    print('== apk native libs on device', flush=True)
    print(r('ls -la /data/app/com.altvos-1/lib/arm/ 2>/dev/null; pm path com.altvos').strip(), flush=True)

    print('== activity dump', flush=True)
    print(r('dumpsys activity activities | grep -iE "altvos|mResumedActivity|mFocusedActivity" | head -20').strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
