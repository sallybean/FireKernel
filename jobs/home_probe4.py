"""Raw logcat dump around the 23:37:27-35 HOME timing test, plus a fresh HOME test with full capture."""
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
    print('== raw logcat 23:37:27-35', flush=True)
    print(rlong("logcat -d -v time | grep -E '23:37:(2[7-9]|3[0-5])' | grep -viE 'CdaBased|Diebus|PeriodicMetric|chatty' | head -120", 60.0).strip(), flush=True)

    print('== current', focus(), flush=True)
    print('== fresh HOME test, raw capture', flush=True)
    rlong('logcat -c', 20.0)
    t0 = time.time()
    rlong('input keyevent KEYCODE_HOME', 20.0)
    print(f'pressed HOME at t={time.time():.3f}', flush=True)
    for i in range(28):
        time.sleep(0.25)
        f = focus()
        if i % 2 == 0:
            print(f'  +{time.time() - t0:.2f}s {f}', flush=True)
    print('== raw logcat of fresh test', flush=True)
    print(rlong("logcat -d -v time | grep -viE 'CdaBased|Diebus|PeriodicMetric|chatty|AlexaFocus|AppStateReporter|AmazonWindowMetrics' | head -200", 60.0).strip(), flush=True)
    base.drop()


if __name__ == '__main__':
    main()
