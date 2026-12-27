"""Capture the full logcat and focus timeline for one HOME press from altvOS."""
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
    return rlong('dumpsys window | grep -E "mCurrentFocus" | head -1', 60.0).strip()


def main():
    base.run('input keyevent KEYCODE_WAKEUP')
    rlong('am start -n com.altvos/.LauncherActivity', 30.0)
    time.sleep(1.5)
    print('start focus:', focus(), flush=True)
    rlong('logcat -c', 20.0)
    t0 = time.time()
    rlong('input keyevent KEYCODE_HOME', 20.0)
    print(f'input returned at +{time.time() - t0:.2f}s', flush=True)
    for i in range(10):
        time.sleep(0.6)
        print(f'  +{time.time() - t0:.2f}s {focus()}', flush=True)
    out = rlong("logcat -d -v time | grep -vE 'CdaBased|Diebus|PeriodicMetric|chatty|AlexaFocus|AppStateReporter|AmazonWindowMetrics|PackageRecency|MouseModeService|blackbird|client.metrics|qdqservice|Dolby|hdmi_cec|OZ-DCS|Input  ' | tail -150", 60.0)
    print('-- logcat after HOME:\n' + out, flush=True)
    print('-- amazon HOME filter block:', flush=True)
    print(rlong("dumpsys package com.amazon.tv.launcher | sed -n '125,150p'", 30.0).strip(), flush=True)
    print('-- altvos filter block:', flush=True)
    print(rlong("dumpsys package com.altvos | sed -n '1,40p'", 30.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
