"""Grep the ActivityManager-side reason for the 5 s HOME redirect delay; check HOME-intent resolution."""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import install_altvos as base

PAT = "ActivityManager|ActivityStarter|ActivityStack|HomeRedirect|Background|Delaying|delay|home key|Home key|FireTVKeyPolicy|CustomHomeButton"


def rlong(cmd, secs=120.0):
    out = base.ensure().shell(cmd, transport_timeout_s=secs, read_timeout_s=secs, timeout_s=secs + 60.0)
    if isinstance(out, bytes):
        out = out.decode('utf-8', 'replace')
    return out


def focus():
    return rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 60.0).strip()


def main():
    base.run('input keyevent KEYCODE_WAKEUP')

    print('== leftover logcat 23:41:3x-4x (last HOME press)', flush=True)
    print(rlong(f"logcat -d -v time | grep -E '23:41:(3[0-9]|4[0-5])' | grep -E '{PAT}' | head -60", 60.0).strip(), flush=True)

    print('== plain HOME intent from shell (preferred activity is altvOS)', flush=True)
    print(rlong('am start -W -a android.intent.action.MAIN -c android.intent.category.HOME', 60.0).strip(), flush=True)
    time.sleep(1.0)
    print('focus:', focus(), flush=True)

    print('== HOME press, fresh logcat', flush=True)
    rlong('am start -n com.altvos/.LauncherActivity', 30.0)
    time.sleep(1.5)
    rlong('logcat -c', 20.0)
    t0 = time.time()
    rlong('input keyevent KEYCODE_HOME', 20.0)
    print(f'input returned +{time.time() - t0:.2f}s', flush=True)
    time.sleep(9.0)
    print('focus after 9s+:', focus(), flush=True)
    print(rlong(f"logcat -d -v time | grep -E '{PAT}' | head -80", 60.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
