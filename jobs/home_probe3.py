"""Probe whether cmd package set-home-activity persists a preferred home, and why resolve ignores it."""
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


def focus():
    return rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -2', 60.0).strip()


HOME = '-a android.intent.action.MAIN -c android.intent.category.HOME'


def main():
    base.run('input keyevent KEYCODE_WAKEUP')
    print('== identity', flush=True)
    print(rlong('id', 15.0).strip(), flush=True)
    print('== baseline resolve', flush=True)
    print(rlong(f'cmd package resolve-activity --brief {HOME}', 30.0).strip(), flush=True)
    print('== baseline query-activities', flush=True)
    print(rlong(f'cmd package query-activities --brief {HOME}', 30.0).strip(), flush=True)
    print('== baseline preferred', flush=True)
    print(rlong('dumpsys package preferred', 30.0).strip()[:4000], flush=True)

    rlong('logcat -c', 20.0)
    print('== set-home-activity altvOS', flush=True)
    print(rlong('cmd package set-home-activity --user 0 com.altvos/.LauncherActivity 2>&1; echo rc=$?', 30.0).strip(), flush=True)
    time.sleep(0.5)

    pref = rlong('dumpsys package preferred', 30.0).strip()
    print('== preferred after', flush=True)
    print(pref[:4000], flush=True)
    landed = 'altvos' in pref.lower()
    print('PREF_LANDED=', landed, flush=True)

    print('== resolve after', flush=True)
    print(rlong(f'cmd package resolve-activity --brief {HOME}', 30.0).strip(), flush=True)
    print('== query-activities after', flush=True)
    print(rlong(f'cmd package query-activities --brief {HOME}', 30.0).strip(), flush=True)
    print('== logcat', flush=True)
    print(rlong("logcat -d -v time | grep -iE 'replacePreferred|PreferredActivity|Result set changed|dangling preferred|Ignoring replace|preferred activity|setHomeActivity' | tail -40", 40.0).strip(), flush=True)
    print('== shell targetSdk', flush=True)
    print(rlong("dumpsys package com.android.shell | grep -iE 'targetSdk|versionCode' | head -6", 30.0).strip(), flush=True)

    if landed:
        print('== HOME press with pref landed', flush=True)
        base.run('input keyevent KEYCODE_HOME')
        t = 0.0
        for wait in [0.4, 0.8, 1.2, 2.0, 4.0]:
            time.sleep(wait)
            t += wait
            print(f'focus +{t:.1f}s:', focus(), flush=True)
        try:
            base.shot('home_probe3_after_home.png')
        except Exception as e:
            print('shot failed', type(e).__name__, e, flush=True)

    base.drop()


if __name__ == '__main__':
    main()
