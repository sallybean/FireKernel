"""Probe what HOME does right now with altvOS + gathin redirector, and whether Fire OS honours a default home."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def focus():
    return rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -2', 60.0).strip()


def main():
    base.run('input keyevent KEYCODE_WAKEUP')
    print('== home resolution', flush=True)
    print(rlong('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME', 30.0).strip(), flush=True)
    print(rlong('dumpsys package preferred-activities 2>/dev/null | head -30', 30.0).strip(), flush=True)

    print('== start altvOS', flush=True)
    print(rlong('am start -W -n com.altvos/.LauncherActivity', 60.0).strip(), flush=True)
    time.sleep(2.0)
    print('focus before HOME:', focus(), flush=True)

    print('== set-home-activity altvOS', flush=True)
    print(rlong('cmd package set-home-activity --user 0 com.altvos/.LauncherActivity 2>&1; echo rc=$?', 30.0).strip(), flush=True)
    print('resolve after set-home:', rlong('cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME', 30.0).strip(), flush=True)
    print(rlong('dumpsys package preferred-activities 2>/dev/null | head -30', 30.0).strip(), flush=True)

    rlong('logcat -c', 20.0)
    print('== press HOME', flush=True)
    rlong('input keyevent KEYCODE_HOME', 20.0)
    for i, wait in enumerate([0.4, 1.0, 1.6, 2.5, 4.0]):
        time.sleep(wait)
        print(f'focus +{sum([0.4, 1.0, 1.6, 2.5, 4.0][:i + 1]):.1f}s:', focus(), flush=True)
    base.shot('home_probe2_after5s.png')
    print('== logcat HomeRedirect/Accessibility', flush=True)
    print(rlong("logcat -d -v time | grep -iE 'HomeRedirect|gathin|altvos|ActivityManager.*(HOME|home)|ActivityTaskManager' | tail -40", 60.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
