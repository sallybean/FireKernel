"""Drive altvOS past the setup wizard and capture the launcher home."""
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
    return rlong('dumpsys window | grep -E "mCurrentFocus|mFocusedApp" | head -4', 60.0).strip()


def main():
    base.run('input keyevent KEYCODE_WAKEUP')
    time.sleep(0.5)
    print('== start', flush=True)
    print(rlong('am start -W -n com.altvos/.LauncherActivity', 60.0).strip(), flush=True)
    time.sleep(2.0)
    print('focus:', focus(), flush=True)
    base.shot('altvos_x0_language.png')

    print('== BACK (defer setup)', flush=True)
    rlong('input keyevent KEYCODE_BACK', 30.0)
    time.sleep(2.5)
    print('focus:', focus(), flush=True)
    base.shot('altvos_x1_home.png')

    print('== RIGHT x4', flush=True)
    for i in range(4):
        rlong('input keyevent KEYCODE_DPAD_RIGHT', 30.0)
        time.sleep(0.6)
    time.sleep(1.0)
    base.shot('altvos_x2_right4.png')

    print('== DOWN x2', flush=True)
    for i in range(2):
        rlong('input keyevent KEYCODE_DPAD_DOWN', 30.0)
        time.sleep(0.6)
    time.sleep(1.0)
    base.shot('altvos_x3_down2.png')

    print('focus:', focus(), flush=True)
    print('proc:', rlong('ps | grep -E "com.altvos" | grep -v grep', 30.0).strip(), flush=True)
    print('crash:', rlong('logcat -b crash -d -v time | tail -20', 60.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
